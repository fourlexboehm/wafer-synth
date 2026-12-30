//! Zig port of host/spi_patch.py. Caller supplies transport + patch storage.
//! Frame layout (mode 0, MSB first, one CS assertion per 8-byte frame):
//! command[7:0] | index[7:0] | page[7:0] | zero[7:0] | data[31:0 BE].
//! Address is page<<8 | index. Page 0 is the main map (cutoff/gate/volume,
//! live timbre, staged pitch/measurement), page 1 holds the per-voice signed
//! filter amounts, page 2 the two shared envelope sets plus the voice-set mask.
//! Capability bit3: envelope-set and filter-amount writes are live.
//! Capability bit4: waveform/filter-mode and resonance writes are live.
//! Capability bit5: voices share envelope sets A/B on page 2 (caps read back
//! as 7 | 0x38; protocol ID 0x57530500).
//! See src/voice_registers.sv, mcu/synth_spi.h.
const std = @import("std");

pub const Waveform = enum(u2) { triangle = 0, saw = 1, pulse = 2, mute = 3 };

/// SVF output select (voice_analog_drive one-hot mux; 0 and 3 select LP).
/// Patch writes accept lowpass/bandpass/highpass only, like FILTER_MODES in
/// spi_patch.py; lowpass_alias exists for readback of raw register value 3.
pub const FilterMode = enum(u2) { lowpass = 0, bandpass = 1, highpass = 2, lowpass_alias = 3 };

pub const full_q12: u32 = 4095 << 12;

/// Q12 codes per 10us tick. Zero duration means immediate (rate 0).
/// Matches slope() in spi_patch.py (ceil, quantized to 10us + Q12 slope).
pub fn slope(milliseconds: f64, distance_q12: u32) !u24 {
    if (!std.math.isFinite(milliseconds) or milliseconds < 0) return error.InvalidDuration;
    if (milliseconds == 0 or distance_q12 == 0) return 0;
    const max_ms: f64 = @as(f64, @floatFromInt(distance_q12)) / 100.0;
    if (milliseconds > max_ms) return error.DurationOutOfRange;
    const v: f64 = @ceil(@as(f64, @floatFromInt(distance_q12)) / (milliseconds * 100.0));
    if (v < 1 or v > 0xffffff) return error.DurationOutOfRange;
    return @intFromFloat(v);
}

pub const Frame = struct {
    command: u8, // 1=read, 2=stage/write, 3=commit
    address: u16, // page<<8 | index
    data: u32,

    pub fn encode(self: Frame, out: *[8]u8) void {
        out[0] = self.command;
        out[1] = @truncate(self.address);
        out[2] = @truncate(self.address >> 8);
        out[3] = 0;
        std.mem.writeInt(u32, out[4..8], self.data, .big);
    }
};

/// Single-word frame. Commands 1/2/3 only, like frame() in spi_patch.py;
/// command 4 (write-commit) is a burst operation, see burst().
pub fn frame(command: u8, address: u16, data: u32) !Frame {
    if (command < 1 or command > 3) return error.InvalidCommand;
    if (command == 3 and (address != 0 or data != 0)) return error.CommitTakesNoAddress;
    return .{ .command = command, .address = address, .data = data };
}

/// One CS assertion: 4-byte header + words at address+k (cf. spi_patch.burst).
/// Command 1 reads (send zeros), 2 stages, 4 stages then commits on CS rise.
pub fn burst(buf: []u8, command: u8, address: u16, words: []const u32) !usize {
    if (command != 1 and command != 2 and command != 4) return error.InvalidCommand;
    if (words.len == 0) return error.EmptyBurst;
    if (@as(u32, address) + words.len - 1 > 0xffff) return error.BurstOutOfRange;
    if (buf.len < 4 + 4 * words.len) return error.BufferTooSmall;
    buf[0] = command;
    buf[1] = @truncate(address);
    buf[2] = @truncate(address >> 8);
    buf[3] = 0;
    for (words, 0..) |w, i| std.mem.writeInt(u32, buf[4 + 4 * i ..][0..4], w, .big);
    return 4 + 4 * words.len;
}

pub const filter_page: u16 = 0x100;
pub const envelope_page: u16 = 0x200; // set s at +8*s: amp 0-3, filter 4-7
pub const voice_sets_addr: u16 = 0x210; // bit v = 1 puts voice v on set B

pub const Envelope = struct {
    attack_ms: f64 = 5,
    decay_ms: f64 = 100,
    sustain: u12 = 3071,
    release_ms: f64 = 10,
};

fn envelopeWords(e: Envelope) ![4]u32 {
    return .{
        try slope(e.attack_ms, full_q12),
        try slope(e.decay_ms, (@as(u32, 4095 - e.sustain)) << 12),
        e.sustain,
        try slope(e.release_ms, full_q12),
    };
}

/// Write shared envelope set s (0 = A, 1 = B); writes are live, no COMMIT.
/// amp/filter select the amp offsets 0-3 and filter offsets 4-7; null leaves
/// that envelope unchanged. Returns frame count (0, 4, or 8).
pub fn envelopeSet(buf: *[8]Frame, set: u1, amp: ?Envelope, filter: ?Envelope) !usize {
    var n: usize = 0;
    const base: u16 = envelope_page + @as(u16, set) * 8;
    if (amp) |a| {
        for (try envelopeWords(a), 0..) |value, i| {
            buf[n] = try frame(2, base + @as(u16, @intCast(i)), value);
            n += 1;
        }
    }
    if (filter) |f| {
        for (try envelopeWords(f), 0..) |value, i| {
            buf[n] = try frame(2, base + 4 + @as(u16, @intCast(i)), value);
            n += 1;
        }
    }
    return n;
}

/// Assign voices to envelope sets: bit v = 1 puts voice v on set B. Live.
pub fn voiceSets(mask: u6) !Frame {
    return frame(2, voice_sets_addr, mask);
}

/// Stage one voice's cutoff and live timbre, then global COMMIT.
/// Returns frame count (always 4). Envelopes come from the voice's shared
/// set, see envelopeSet/voiceSets. Resonance/cutoff are raw codes; this
/// helper does not smooth live resonance edits (use mcu/synth_smoothing.h).
/// filter_mode lowpass_alias is rejected on write, like FILTER_MODES.
pub fn voicePatch(buf: *[4]Frame, voice: u3, waveform: Waveform, filter_mode: FilterMode, cutoff: u12, resonance: u12) !usize {
    if (filter_mode == .lowpass_alias) return error.InvalidFilterMode;
    buf[0] = try frame(2, 8 + @as(u16, voice), cutoff);
    buf[1] = try frame(2, 68 + @as(u16, voice) * 8, @intFromEnum(waveform) | (@as(u32, @intFromEnum(filter_mode)) << 2));
    buf[2] = try frame(2, 69 + @as(u16, voice) * 8, resonance);
    buf[3] = try frame(3, 0, 0);
    return 4;
}

pub const VoicePatch = struct {
    waveform: Waveform = .triangle,
    filter_mode: FilterMode = .lowpass,
    cutoff: u12 = 2048,
    resonance: u12 = 0,
};

/// Convenience wrapper with struct defaults.
pub fn voicePatchDefault(buf: *[4]Frame, voice: u3, p: VoicePatch) !usize {
    return voicePatch(buf, voice, p.waveform, p.filter_mode, p.cutoff, p.resonance);
}

/// Stage one voice's signed filter-envelope amount (page 1, live, no COMMIT).
/// Cutoff = base + amount*level/4096 clamped to 0..4095, amount -4096..4095.
pub fn filterEnvelope(voice: u3, amount: i13) !Frame {
    if (amount < -4096 or amount > 4095) return error.AmountOutOfRange;
    return frame(2, filter_page + @as(u16, voice) * 8 + 4, @as(u13, @bitCast(amount)) & 0x1fff);
}

/// Resonance code for a resonance/cutoff current ratio, 0..3.5 (cf.
/// filter_resonance_word in spi_patch.py). The RTL scales the code by the
/// modulated cutoff, so the ladder's feedback gain holds as cutoff sweeps.
/// Nominal: ~1 gives a +7 dB peak, self-oscillation near 2.5.
pub fn filterResonanceWord(ratio: f64) !u12 {
    if (!std.math.isFinite(ratio) or ratio < 0 or ratio > 3.5) return error.InvalidResonance;
    return @intFromFloat(@min(4095.0, @floor(ratio * 4096.0 / 3.5 + 0.5)));
}

test "slope reset values" {
    // ceil() like spi_patch.py. Reset defaults in voice_registers (33546 /
    // 16773) differ by 1 LSB — negligible (0.003%), formula stays identical.
    try std.testing.expectEqual(@as(u24, 33547), try slope(5, full_q12));
    try std.testing.expectEqual(@as(u24, 16774), try slope(10, full_q12));
    try std.testing.expectEqual(@as(u24, 0), try slope(0, full_q12));
}

test "voice patch frame layout matches spi_patch.py" {
    var buf: [4]Frame = undefined;
    const n = try voicePatchDefault(&buf, 5, .{ .waveform = .pulse, .cutoff = 900, .resonance = 1234 });
    try std.testing.expectEqual(@as(usize, 4), n);
    try std.testing.expectEqual(@as(u16, 13), buf[0].address);
    try std.testing.expectEqual(@as(u16, 108), buf[1].address);
    try std.testing.expectEqual(@as(u16, 109), buf[2].address);
    try std.testing.expectEqual(@as(u8, 3), buf[3].command);
    try std.testing.expectEqual(@as(u32, 900), buf[0].data);
    try std.testing.expectEqual(@as(u32, 2), buf[1].data); // pulse + lowpass<<2
    try std.testing.expectEqual(@as(u32, 1234), buf[2].data);
}

test "envelope set layout matches spi_patch.py" {
    var buf: [8]Frame = undefined;
    const n = try envelopeSet(&buf, 1, .{ .sustain = 2048 }, .{ .attack_ms = 0, .sustain = 4095 });
    try std.testing.expectEqual(@as(usize, 8), n);
    try std.testing.expectEqual(@as(u16, 0x208), buf[0].address);
    try std.testing.expectEqual(@as(u16, 0x20f), buf[7].address);
    try std.testing.expectEqual(@as(u32, 2048), buf[2].data);
    try std.testing.expectEqual(@as(u32, 0), buf[4].data); // attack 0 -> immediate
}

test "filter amount encoding matches spi_patch.py" {
    const f = try filterEnvelope(5, -2048);
    try std.testing.expectEqual(@as(u16, 0x12c), f.address);
    try std.testing.expectEqual(@as(u32, 0x1800), f.data);
}

test "resonance mapping anchors match spi_patch.py" {
    try std.testing.expectEqual(@as(u12, 0), try filterResonanceWord(0));
    try std.testing.expectEqual(@as(u12, 702), try filterResonanceWord(0.6));
    try std.testing.expectEqual(@as(u12, 2926), try filterResonanceWord(2.5));
    try std.testing.expectEqual(@as(u12, 4095), try filterResonanceWord(3.5));
    try std.testing.expectError(error.InvalidResonance, filterResonanceWord(3.6));
}
