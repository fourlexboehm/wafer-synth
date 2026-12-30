//! Shared MCU firmware -> real RTL SPI -> software analog twin.
const std = @import("std");
const voice_mod = @import("voice.zig");
const zw = @import("zw_rtl");
const config = @import("render_config");
const SR: u32 = 48000;

const Renderer = struct {
    dut: *zw.ZwDut,
    clock_hz: u32,
    pcm: []i16,
    voices: [6]voice_mod.Voice,
    phases: [6]f64 = @splat(0),
    frequencies: [6]f64 = @splat(32.7031956626),
    sample_acc: u32 = 0,
    samples: usize = 0,
    peak: f32 = 0,
    tail_energy: f64 = 0,

    fn clock(context: ?*anyopaque) callconv(.c) void {
        const self: *Renderer = @ptrCast(@alignCast(context.?));
        var feedback: u8 = 0;
        for (0..6) |i| {
            self.phases[i] += self.frequencies[i] / @as(f64, @floatFromInt(self.clock_hz));
            self.phases[i] -= @floor(self.phases[i]);
            if (self.phases[i] < 0.5) feedback |= @as(u8, 1) << @intCast(i);
        }
        zw.zw_set_osc_feedback(self.dut, feedback);
        self.sample_acc += SR;
        if (self.sample_acc < self.clock_hz) return;
        self.sample_acc -= self.clock_hz;
        if (self.samples * 2 >= self.pcm.len) return;
        var outs: [6]f32 = undefined;
        for (&self.voices, 0..) |*voice, i| {
            const vi: c_int = @intCast(i);
            voice.setPitch(@intCast(zw.zw_octave(self.dut, vi)), @intCast(zw.zw_fine(self.dut, vi)));
            self.frequencies[i] = voice.freq_hz;
            voice.waveform = @fromBackingInt(@intCast(zw.zw_waveform(self.dut, vi)));
            voice.filter_mode = @fromBackingInt(@intCast(zw.zw_filter_mode(self.dut, vi)));
            // Filter modulation is already in RTL cutoff; physical master volume is absent.
            outs[i] = voice.process(@intCast(zw.zw_cutoff(self.dut, vi)), @intCast(zw.zw_resonance(self.dut, vi)), 0, 0, @intCast(zw.zw_envelope(self.dut, vi)), 4095);
        }
        const mixed = voice_mod.mixStereo(&outs);
        if (self.samples > SR * 7 / 2)
            self.tail_energy += @as(f64, mixed.l * mixed.l + mixed.r * mixed.r) / 2;
        self.peak = @max(self.peak, @max(@abs(mixed.l), @abs(mixed.r)));
        self.pcm[2 * self.samples] = @intFromFloat(std.math.clamp(mixed.l, -1, 1) * 32767);
        self.pcm[2 * self.samples + 1] = @intFromFloat(std.math.clamp(mixed.r, -1, 1) * 32767);
        self.samples += 1;
    }
};

fn advance(d: *zw.ZwDut, fw: *zw.synth_firmware, deadline: u64) void {
    while (zw.zw_cycles(d) < deadline) {
        zw.zw_step(d, @intCast(@min(deadline - zw.zw_cycles(d), zw.zw_clock_hz(d) / 1000)));
        zw.synth_firmware_tick(fw);
    }
}

pub fn main() !void {
    var gpa = std.heap.DebugAllocator(.{}){};
    defer _ = gpa.deinit();
    const alloc = gpa.allocator();
    const out_path = if (config.solo) "mcu_solo.wav" else "mcu_six_voice.wav";
    const d = zw.zw_create(config.clock_hz) orelse return error.ModelClockMismatch;
    defer zw.zw_destroy(d);
    const fw = zw.zw_mcu_create(d) orelse return error.FirmwareAllocation;
    defer zw.synth_firmware_destroy(fw);
    const total_n = 4 * SR;
    const pcm = try alloc.alloc(i16, total_n * 2);
    defer alloc.free(pcm);
    var renderer = Renderer{ .dut = d, .clock_hz = config.clock_hz, .pcm = pcm, .voices = @splat(voice_mod.Voice.init(@floatFromInt(SR))) };
    zw.zw_set_clock_callback(d, Renderer.clock, &renderer);
    defer zw.zw_set_clock_callback(d, null, null);
    const origin = zw.zw_cycles(d);
    zw.synth_firmware_start(fw);
    if (!zw.synth_firmware_ready(fw)) return error.FirmwareDiscovery;
    const chord: []const u8 = if (config.solo) &.{60} else &.{ 60, 64, 67, 72, 76, 79 };
    const mask: u8 = if (config.solo) 1 else 63;
    for (chord) |note| zw.synth_firmware_note_on(fw, 1, note, 100);
    if (zw.zw_gate(d) != mask) return error.NoteOnGates;
    advance(d, fw, origin + config.clock_hz);
    zw.synth_firmware_cc(fw, 1, 64, 127);
    for (chord) |note| zw.synth_firmware_note_off(fw, 1, note, 0);
    if (zw.zw_gate(d) != mask) return error.SustainGates;
    advance(d, fw, origin + config.clock_hz * 3 / 2);
    zw.synth_firmware_cc(fw, 1, 64, 0);
    if (zw.zw_gate(d) != 0) return error.SustainRelease;
    advance(d, fw, origin + config.clock_hz * 9 / 5);
    for (chord) |note| zw.synth_firmware_note_on(fw, 1, note, 100);
    zw.synth_firmware_cc(fw, 1, 23, 127);
    zw.synth_firmware_cc(fw, 1, 71, 32);
    advance(d, fw, origin + config.clock_hz * 3);
    var calibrated: usize = 0;
    for (0..6) |v| for (24..121) |note| {
        if (zw.synth_firmware_calibrated(fw, @intCast(v), @intCast(note)) != 0) calibrated += 1;
    };
    if (calibrated < chord.len) return error.TuningDidNotConverge;
    for (chord) |note| zw.synth_firmware_note_off(fw, 1, note, 0);
    if (zw.zw_gate(d) != 0) return error.NoteOffGates;
    advance(d, fw, origin + config.clock_hz * 4);
    if (renderer.samples != total_n or renderer.peak <= 0.000001 or !std.math.isFinite(renderer.peak))
        return error.InvalidAudio;
    const tail_rms = std.math.sqrt(renderer.tail_energy / (SR / 2));
    if (tail_rms > 0.000001) return error.ReleaseDidNotSilence;
    // The same application also exercises voice stealing and immediate panic.
    for (60..67) |note| zw.synth_firmware_note_on(fw, 1, @intCast(note), 100);
    if (zw.zw_gate(d) != 63) return error.VoiceStealing;
    zw.synth_firmware_cc(fw, 1, 120, 0);
    if (zw.zw_gate(d) != 0) return error.PanicGates;
    for (0..6) |v| if (zw.zw_envelope(d, @intCast(v)) != 0) return error.PanicEnvelope;
    const data_bytes: u32 = @intCast(pcm.len * 2);
    // WAV write (16-bit stereo)
    const io = std.Io.Threaded.global_single_threaded.io();
    var buf: std.ArrayList(u8) = .empty;
    defer buf.deinit(alloc);
    try buf.appendSlice(alloc, "RIFF");
    var tmp: [4]u8 = undefined;
    std.mem.writeInt(u32, &tmp, 36 + data_bytes, .little);
    try buf.appendSlice(alloc, &tmp);
    try buf.appendSlice(alloc, "WAVEfmt ");
    std.mem.writeInt(u32, &tmp, 16, .little);
    try buf.appendSlice(alloc, &tmp);
    const hdr: [16]u8 = .{
        1, 0, // PCM
        2, 0, // stereo
        0x80, 0xBB, 0, 0, // 48000
        0x00, 0x77, 0x01, 0x00, // byte rate 192000
        4, 0, // block align
        16, 0, // bits
    };
    try buf.appendSlice(alloc, &hdr);
    try buf.appendSlice(alloc, "data");
    std.mem.writeInt(u32, &tmp, data_bytes, .little);
    try buf.appendSlice(alloc, &tmp);
    for (pcm) |s| {
        var b: [2]u8 = undefined;
        std.mem.writeInt(i16, &b, s, .little);
        try buf.appendSlice(alloc, &b);
    }
    var file = try std.Io.Dir.cwd().createFile(io, out_path, .{ .truncate = true });
    defer file.close(io);
    try file.writeStreamingAll(io, buf.items);

    std.debug.print("MCU firmware -> SPI -> RTL -> twin: {s}, {d} calibrated voices, peak={d:.5}, tail_rms={d:.8}\n", .{ out_path, calibrated, renderer.peak, tail_rms });
}
