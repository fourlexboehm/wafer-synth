//! Zig port of host/tuning.py. No transport owned here; the SPI client
//! supplies full-duplex 8-byte transfers (here against the zw_rtl wrapper).
//! Raw pitch word: bit15 enables override, bits14:12 octave, bits11:0 fine.
//! Measurement status word: valid/timeout/busy/phase/sequence/ticks, cf.
//! src/osc_measure.sv via src/voice_tuning.sv. Measurement registers live at
//! page 0 index 176+voice; protocol ID is 0x57530500.
const std = @import("std");
const spi = @import("zwspi");

pub const periods: u32 = 32;
pub const protocol_id: u32 = 0x57530500;
pub const measurement_base: u16 = 176;
pub const default_max_step: u12 = 64;

pub fn rawPitchWord(octave: u3, fine: u12) u16 {
    return 0x8000 | (@as(u16, octave) << 12) | fine;
}

pub const Pitch = struct { octave: u3, fine: u12 };

/// Host-side MIDI-to-DAC starting guess, not calibrated pitch.
pub fn nominalPitch(midi_note: f64) !Pitch {
    return vcoPitch(midi_note, 24);
}

/// The reset saw runs roughly an octave above the triangle, so it plays MIDI 36..132.
pub fn nominalSawPitch(midi_note: f64) !Pitch {
    return vcoPitch(midi_note, 36);
}

fn vcoPitch(midi_note: f64, lowest: f64) !Pitch {
    if (!std.math.isFinite(midi_note) or midi_note < lowest or midi_note > lowest + 96)
        return error.NoteOutOfRange;
    const relative = (midi_note - lowest) / 12;
    const octave: u3 = @intFromFloat(@min(7, @floor(relative)));
    const frac = relative - @as(f64, @floatFromInt(octave));
    const fine: u12 = @intFromFloat(@min(4095, @floor((std.math.pow(f64, 2, frac) - 1) * 4096 + 0.5)));
    return .{ .octave = octave, .fine = fine };
}

pub fn measurementControl(phase: u1, enable: bool) u32 {
    return (@as(u32, phase) << 1) | @intFromBool(enable);
}

/// Stage raw pitch + fresh measurement request, then global COMMIT.
/// Toggle phase on every request; changing phase clears the held result.
pub fn tuningFrames(buf: *[3]spi.Frame, voice: u3, octave: u3, fine: u12, phase: u1) !usize {
    const base: u16 = 64 + @as(u16, voice) * 8;
    buf[0] = try spi.frame(2, base + 6, rawPitchWord(octave, fine));
    buf[1] = try spi.frame(2, base + 7, measurementControl(phase, true));
    buf[2] = try spi.frame(3, 0, 0);
    return 3;
}

pub const Measurement = struct {
    valid: bool,
    timeout: bool,
    busy: bool,
    phase: u1,
    sequence: u4,
    ticks: u24,

    pub fn decode(word: u32) Measurement {
        return .{
            .valid = word & (1 << 31) != 0,
            .timeout = word & (1 << 30) != 0,
            .busy = word & (1 << 29) != 0,
            .phase = @truncate((word >> 28) & 1),
            .sequence = @truncate((word >> 24) & 15),
            .ticks = @truncate(word & 0xffffff),
        };
    }

    pub fn frequency(self: Measurement, clock_hz: f64, expected_phase: u1) !f64 {
        if (self.phase != expected_phase) return error.StalePhase;
        if (self.timeout) return error.Timeout;
        if (!self.valid or self.busy or self.ticks == 0) return error.NotComplete;
        if (!std.math.isFinite(clock_hz) or clock_hz <= 0) return error.BadClock;
        return @as(f64, @floatFromInt(periods)) * clock_hz / @as(f64, @floatFromInt(self.ticks));
    }
};

/// Bounded nominal-linear current-DAC correction, octave fixed.
pub fn correction(fine: u12, measured_hz: f64, target_hz: f64, max_step: u12) !u12 {
    if (max_step == 0) return error.BadStep;
    if (!std.math.isFinite(measured_hz) or measured_hz <= 0) return error.BadFrequency;
    if (!std.math.isFinite(target_hz) or target_hz <= 0) return error.BadFrequency;
    const proposed: i32 = @intFromFloat(@floor((4096 + @as(f64, @floatFromInt(fine))) * target_hz / measured_hz - 4096 + 0.5));
    if (proposed < 0 or proposed > 4095) return error.FineRangeExhausted;
    const delta = @max(-@as(i32, max_step), @min(@as(i32, max_step), proposed - @as(i32, fine)));
    return @intCast(@as(i32, fine) + delta);
}

/// Protocol gate for closed-loop tuning: raw pitch + measurement caps.
/// Mirrors SPIClient.check_protocol in tuning.py: protocol ID at 240,
/// raw-pitch/measurement capability bits (1|2) at 243, SPI host at 241.
pub fn checkProtocol(protocol: u32, capabilities: u32, host: u32) !void {
    if (protocol != protocol_id or capabilities & 3 != 3 or host != 1)
        return error.ProtocolMismatch;
}

test "nominal pitch anchors" {
    const a4 = try nominalPitch(69);
    // 69-24=45, /12=3.75 -> octave 3
    try std.testing.expectEqual(@as(u3, 3), a4.octave);
    const c4 = try nominalPitch(60);
    try std.testing.expectEqual(@as(u3, 3), c4.octave);
    // saw A5 is the VCO's A4
    try std.testing.expectEqual(a4, try nominalSawPitch(81));
    try std.testing.expectError(error.NoteOutOfRange, nominalSawPitch(24));
}

test "measurement decode round trip" {
    // valid=1, phase=1, seq=2, ticks=727273 (@10MHz, 440Hz, 32 periods)
    const word: u32 = (1 << 31) | (1 << 28) | (2 << 24) | 727273;
    const m = Measurement.decode(word);
    try std.testing.expect(m.valid and !m.timeout and !m.busy);
    try std.testing.expectEqual(@as(u1, 1), m.phase);
    const f = try m.frequency(10_000_000, 1);
    try std.testing.expect(@abs(f - 440.0) < 1.0);
}

test "protocol gate" {
    try checkProtocol(0x57530500, 0x3f, 1);
    try std.testing.expectError(error.ProtocolMismatch, checkProtocol(0x57530400, 0x3f, 1));
    try std.testing.expectError(error.ProtocolMismatch, checkProtocol(0x57530500, 0x3c, 1));
}
