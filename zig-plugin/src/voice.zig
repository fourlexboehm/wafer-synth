//! Software twin of the synth_voice hard macro + synth_common mixer.
//!
//! Signal path (cf. analog/voice/synth_voice.spice):
//!   pitch DAC -> triangle VCO -> wave_selector -> 4-pole ladder -> VCA -> mix
//! DAC words arrive as single 5 V wires from src/voice_analog_drive.sv; the
//! macro makes complements locally. Pitch is octave one-hot + 12-bit fine
//! through pitch_current; envelope/cutoff/damping go through R-2R ladders +
//! control_current converters (cutoff quad at 1/4 scale, damping at 7/8).
//! The filter is a fully differential four-pole ladder whose resonance feeds
//! back (y4 - in), so the bass holds at any resonance. Filter mode one-hot
//! selects a differential tap into the VCA: LP = y4, BP = stage-2 input
//! (y1 - y2), HP = stage-1 input (in - y1). synth_common.spice supplies shared bias, vref-derived VCO thresholds
//! and the stereo mixer: complementary 2:1 pan into inverting line amps,
//! gain 3 favored / 1.5 (cf. build_stereo_mixer.py).
//!
//! This file models that path functionally: triangle-core VCO with BLEP/BLAMP,
//! wave blend per wave_selector, a zero-delay-feedback ladder standing in for
//! the OTA ladder (same LP/BP/HP taps as voice_filter.spice),
//! sublinear VCA + soft clip, equal-sum dual-mono mix. Nominal code->Hz/Q
//! curves are placeholders for measured tables; swap in calibration data
//! without touching the voice.
//!
//! What this validates: tuning feel, EG curves, resonance Q, patch workflow.
//! What it does NOT validate: noise, offset, mismatch, headroom clipping,
//! reference/DAC noise, banked-degeneration or follower variants — ngspice
//! stays truth there (see analog/voice/README.md).
const std = @import("std");

pub const Waveform = enum(u2) { triangle = 0, saw = 1, pulse = 2, mute = 3 };

/// Filter tap mux (voice_analog_drive one-hot fm: LP, BP, HP; 0 and 3 select
/// LP). Only meaningful with the ladder macro; the retired one-pole
/// baseline has no BP/HP tap, so one_pole kind always yields lowpass
/// (documented hardware behavior: mode selects a nonexistent output there).
pub const FilterMode = enum(u2) { lowpass = 0, bandpass = 1, highpass = 2, lowpass_alias = 3 };

/// MIDI 24 (C1) = octave 0, fine 0. Inverse of tuning.nominalPitch.
pub fn freqFromWord(octave: u3, fine: u12) f32 {
    const frac: f32 = @as(f32, @floatFromInt(octave)) +
        std.math.log2(1.0 + @as(f32, @floatFromInt(fine)) / 4096.0);
    const midi: f32 = 24.0 + frac * 12.0;
    return 440.0 * std.math.pow(f32, 2.0, (midi - 69.0) / 12.0);
}

/// Nominal cutoff mapping: code 0..4095 -> 20Hz..20kHz exponential.
/// Placeholder for the measured code->Hz table; swapped for calibration data
/// without touching the voice. Hardware cutoff is the modulated vcf_cv:
/// base + amount*level/4096 clamped to 12 bits (see modulatedCutoff, one
/// shared multiplier visiting a voice per clock in composed_control).
pub fn cutoffHz(code: u12) f32 {
    return 20.0 * std.math.pow(f32, 2.0, @as(f32, @floatFromInt(code)) / 4095.0 * 10.0);
}

/// Hardware cutoff modulation: base + amount*level/4096, clamped 0..4095.
/// amount is signed -4096..4095 (page 1), level is the voice's filter EG.
pub fn modulatedCutoff(base: u12, amount: i13, level: u12) u12 {
    const mod: i32 = @as(i32, base) +
        @divTrunc(@as(i32, amount) * @as(i32, level), 4096);
    return @truncate(@as(u32, @intCast(@min(4095, @max(0, mod)))));
}

/// Ladder feedback gain from the resonance code. The RTL scales the damping
/// DAC by the modulated cutoff, so the resonance/cutoff current ratio is
/// 3.5*code/4096 at any cutoff; self-oscillation (k = 4) sets in near ratio
/// 2.5 in voice_filter.spice. Nominal, not calibrated. Retired one-pole
/// ignores resonance.
pub fn resonanceK(code: u12) f32 {
    return 5.6 * @as(f32, @floatFromInt(code)) / 4096.0;
}

fn fastTanh(x: f32) f32 {
    if (x > 3.0) return 1.0;
    if (x < -3.0) return -1.0;
    const x2 = x * x;
    return x * (27.0 + x2) / (27.0 + 9.0 * x2);
}

/// PolyBLEP step correction (cf. zminimoog board1_oscillators).
/// t: phase 0..1, dt: phase increment per sample.
fn blep(t: f32, dt: f32) f32 {
    if (t < dt) {
        const n = t / dt;
        return n + n - n * n - 1.0;
    } else if (t > 1.0 - dt) {
        const n = (t - 1.0) / dt;
        return n * n + n + n + 1.0;
    }
    return 0.0;
}

/// PolyBLAMP slope correction (integral of BLEP) for triangle corners.
fn blamp(t: f32, dt: f32, scale: f32) f32 {
    if (t < dt) {
        const n = t / dt;
        return scale * dt * (n * n * n * n / 4.0 - n * n * n / 3.0);
    } else if (t > 1.0 - dt) {
        const n = (t - 1.0) / dt + 1.0;
        return scale * dt * (n * n * n * n / 4.0 + n * n * n / 3.0 - n);
    }
    return 0.0;
}

pub const FilterKind = enum { one_pole, resonant };

pub const Voice = struct {
    sample_rate: f32,
    phase: f32 = 0, // 0..1 VCO phase
    freq_hz: f32 = 440,
    waveform: Waveform = .triangle,
    filter_mode: FilterMode = .lowpass,
    pulse_width: f32 = 0.5,
    kind: FilterKind = .resonant,

    // one-pole state (OTA-C + follower)
    lp: f32 = 0,
    // ladder state: one TPT integrator per stage
    ladder: [4]f32 = .{ 0, 0, 0, 0 },

    // smoothed coefficients
    g: f32 = 0, // one-pole
    ladder_g: f32 = 0,
    ladder_k: f32 = 0,

    pub fn init(sample_rate: f32) Voice {
        return .{ .sample_rate = sample_rate };
    }

    pub fn setPitch(self: *Voice, octave: u3, fine: u12) void {
        self.freq_hz = freqFromWord(octave, fine);
    }

    pub fn setFilterMode(self: *Voice, mode: FilterMode) void {
        self.filter_mode = mode;
    }

    /// Advance one sample. Control inputs are raw 12-bit codes + EG levels.
    /// Returns mono voice output in roughly -1..1 (pre-mixer).
    pub fn process(
        self: *Voice,
        cutoff_code: u12,
        resonance_code: u12,
        filter_amount: i13,
        filter_level: u12, // 0..4095 filter EG
        amp_level: u12, // 0..4095 amp ADSR
        volume: u12, // master 12b
    ) f32 {
        // --- VCO: triangle core with observed comparator/latch feedback
        // (cf. voice_vco_observed + pitch_current; raw ~441Hz at A4, not
        // calibrated). Bandlimited naively: BLEP on steps (saw/pulse), BLAMP on triangle
        // corners. Without this, ultrasonic harmonics fold back as inharmonic
        // shimmer that reads as unsteady pitch on sustained notes.
        const dt: f32 = self.freq_hz / self.sample_rate;
        self.phase += dt;
        if (self.phase >= 1.0) self.phase -= 1.0;
        // The VCO resets its ramp in saw mode, which runs roughly an octave
        // above the triangle at the same code.
        const saw_phase: f32 = @mod(2.0 * self.phase, 1.0);
        const saw: f32 = (2.0 * saw_phase - 1.0) - blep(saw_phase, 2.0 * dt);
        const tri_raw: f32 = 2.0 * @abs(2.0 * self.phase - 1.0) - 1.0;
        // peak (+1) at phase 0, trough (-1) at 0.5; slopes ±4, change 8.
        const tri: f32 = tri_raw - blamp(self.phase, dt, 8.0) +
            blamp(@mod(self.phase + 0.5, 1.0), dt, 8.0);
        const pls_raw: f32 = if (self.phase < self.pulse_width) 1.0 else -1.0;
        const pls: f32 = pls_raw + blep(self.phase, dt) -
            blep(@mod(self.phase + (1.0 - self.pulse_width), 1.0), dt);
        const osc: f32 = switch (self.waveform) {
            .triangle => tri,
            .saw => saw,
            .pulse => pls,
            .mute => 0,
        };

        // --- filter cutoff with EG (cf. composed_control modulated vcf_cv).
        // Callers may pass the hardware-modulated vcf_cv with amount=0, or
        // the base code plus amount/level; both land on the same eff.
        const mod: i32 = @as(i32, cutoff_code) +
            @divTrunc(@as(i32, filter_amount) * @as(i32, filter_level), 4096);
        const eff: u12 = @truncate(@as(u32, @intCast(@min(4095, @max(0, mod)))));

        var filtered: f32 = osc;
        switch (self.kind) {
            .one_pole => {
                const fc = cutoffHz(eff);
                const target_g: f32 = 1.0 - @exp(-2.0 * std.math.pi * fc / self.sample_rate);
                self.g += 0.02 * (target_g - self.g); // de-click param smoothing
                self.lp += self.g * (osc - self.lp);
                filtered = self.lp;
                // baseline one-pole: resonance/mode taps don't exist in
                // hardware here; twin holds lowpass.
            },
            .resonant => {
                const fc = cutoffHz(eff);
                const target_g: f32 = std.math.tan(std.math.pi * @min(fc, self.sample_rate * 0.45) / self.sample_rate);
                self.ladder_g += 0.02 * (target_g - self.ladder_g);
                self.ladder_k += 0.02 * (resonanceK(resonance_code) - self.ladder_k);
                const g = self.ladder_g;
                const big_g = g / (1.0 + g);
                // Zero-delay solve of the linear ladder for y4, then saturate
                // the bass-compensated feedback k*(y4 - in) the way the
                // resonance OTA's tanh does; that bounds self-oscillation.
                var s_sum: f32 = 0;
                for (self.ladder) |st| s_sum = s_sum * big_g + st / (1.0 + g);
                const g4 = big_g * big_g * big_g * big_g;
                const k = self.ladder_k;
                const y4_est = (g4 * (1.0 + k) * osc + s_sum) / (1.0 + k * g4);
                var u: f32 = osc - k * fastTanh(y4_est - osc);
                var y: [4]f32 = undefined;
                for (&self.ladder, 0..) |*st, i| {
                    const v = (u - st.*) * big_g;
                    y[i] = v + st.*;
                    st.* = y[i] + v;
                    u = y[i];
                }
                // Tap levels relative to LP as in voice_filter.spice: BP is
                // the stage-2 OTA input (y1-y2)/10 and HP the stage-1 input,
                // against the y4/20 LP tap.
                filtered = switch (self.filter_mode) {
                    .lowpass, .lowpass_alias => y[3],
                    .bandpass => 2.0 * (y[0] - y[1]),
                    .highpass => 1.46 * (osc - y[0]),
                };
            },
        }

        // --- VCA: current-controlled diff pair via control_current from the
        // envelope R-2R ladder, sublinear + soft clip. Nominal curve fit to
        // voice_vca.spice standalone points; calibrated gain table replaces
        // the exponent without touching the voice.
        const e: f32 = @as(f32, @floatFromInt(amp_level)) / 4095.0;
        const v: f32 = @as(f32, @floatFromInt(volume)) / 4095.0;
        const gain: f32 = std.math.pow(f32, e, 1.6) * v;
        return fastTanh(filtered * (1.0 + 2.0 * gain)) * gain;
    }

    /// Comparator square for osc_measure feedback (cf. voice_tuning.sv).
    pub fn feedback(self: *const Voice) bool {
        const tri: f32 = 2.0 * @abs(2.0 * self.phase - 1.0) - 1.0;
        return tri > 0;
    }
};

/// Six-voice stereo mixer (synth_common voice_stereo_mixer as generated by
/// build_stereo_mixer.py): complementary 2:1 pan — even voices favored left,
/// odd favored right — into inverting line amps with gain 3 favored / 1.5.
/// The inversion is inaudible and omitted; absolute level is normalized for
/// digital headroom (hardware clips harder) while relative pan law is exact.
pub const StereoMix = struct { l: f32, r: f32 };

pub fn mixStereo(out: []const f32) StereoMix {
    var l: f32 = 0;
    var r: f32 = 0;
    for (out, 0..) |x, i| {
        const favored_l = (i % 2 == 0);
        const wl: f32 = if (favored_l) 3.0 else 1.5;
        const wr: f32 = if (favored_l) 1.5 else 3.0;
        l += x * wl;
        r += x * wr;
    }
    return .{ .l = fastTanh(l / 6.0) * 0.9, .r = fastTanh(r / 6.0) * 0.9 };
}

test "stereo pan law is complementary 2:1" {
    // voice 0 favored left, voice 1 favored right; pre-saturation region.
    const m0 = mixStereo(&[_]f32{ 0.1, 0, 0, 0, 0, 0 });
    try std.testing.expect(m0.l > m0.r * 1.9 and m0.l < m0.r * 2.1);
    const m1 = mixStereo(&[_]f32{ 0, 0.1, 0, 0, 0, 0 });
    try std.testing.expect(m1.r > m1.l * 1.9 and m1.r < m1.l * 2.1);
    // silence in, silence out
    const m = mixStereo(&[_]f32{ 0, 0, 0, 0, 0, 0 });
    try std.testing.expectEqual(@as(f32, 0), m.l);
    try std.testing.expectEqual(@as(f32, 0), m.r);
}

test "blep removes the saw wrap jump" {
    // Naive saw jumps ~2.0 between its last and first sample; corrected must
    // step by ~one ramp increment (2*dt) instead.
    const dt: f32 = 440.0 / 48000.0;
    const naive_jump = @abs((2.0 * (1.0 - dt) - 1.0) - (2.0 * 0.0 - 1.0));
    try std.testing.expect(naive_jump > 1.9);
    const c_end: f32 = (2.0 * (1.0 - 1e-6) - 1.0) - blep(1.0 - 1e-6, dt);
    const c_first: f32 = (2.0 * 0.0 - 1.0) - blep(0.0, dt);
    // bandlimited step lands back at the post-step value: no jump
    try std.testing.expect(@abs(c_end - c_first) < 1e-3);
}

test "blamp keeps triangle corners smooth" {
    // Second difference through a corner stays bounded (no kink): naive
    // triangle has slope change 8, corrected must be near-linear.
    const dt: f32 = 440.0 / 48000.0;
    const d: f32 = dt / 2.0;
    const triAt = struct {
        fn f(p: f32) f32 {
            const raw: f32 = 2.0 * @abs(2.0 * p - 1.0) - 1.0;
            return raw - blamp(p, dt, 8.0) + blamp(@mod(p + 0.5, 1.0), dt, 8.0);
        }
    }.f;
    // trough at 0.5
    const kink = @abs(triAt(0.5 - d) - 2.0 * triAt(0.5) + triAt(0.5 + d));
    try std.testing.expect(kink < 4.0 * dt);
}

test "A4 word gives ~440Hz" {
    const f = freqFromWord(3, 2793);
    try std.testing.expect(@abs(f - 440.0) < 2.0);
}

test "cutoff modulation clamps" {
    try std.testing.expectEqual(@as(u12, 4095), modulatedCutoff(4095, 4095, 4095));
    try std.testing.expectEqual(@as(u12, 0), modulatedCutoff(0, -4096, 4095));
    try std.testing.expectEqual(@as(u12, 2048), modulatedCutoff(2048, 0, 4095));
}

test "voice renders and mutes" {
    var v = Voice.init(48000);
    v.setPitch(3, 2793);
    v.waveform = .triangle;
    var sum: f32 = 0;
    for (0..4800) |_| sum += @abs(v.process(2048, 0, 0, 0, 4095, 4095));
    try std.testing.expect(sum > 10.0);
    // mute cuts the oscillator; the filter state rings out, so drain it.
    v.waveform = .mute;
    var last: f32 = 1;
    for (0..48000) |_| last = v.process(2048, 0, 0, 0, 4095, 4095);
    try std.testing.expect(@abs(last) < 1e-4);
    // amp gate-off is the true fast mute.
    const off = v.process(2048, 0, 0, 0, 0, 4095);
    try std.testing.expectEqual(@as(f32, 0), off);
}

test "ladder keeps the bass at high resonance" {
    // A 55 Hz triangle far below a ~2.5 kHz cutoff: the bass-compensated
    // feedback leaves the passband level alone (a plain ladder loses 1/(1+k)).
    var levels: [2]f32 = undefined;
    for ([_]u12{ 0, 2000 }, 0..) |code, i| {
        var v = Voice.init(48000);
        v.setPitch(1, 0);
        var sum: f32 = 0;
        for (0..48000) |n| {
            _ = v.process(2700, code, 0, 0, 4095, 4095);
            if (n >= 24000) sum += @abs(v.ladder[3]);
        }
        levels[i] = sum;
    }
    try std.testing.expect(@abs(levels[1] / levels[0] - 1.0) < 0.15);
}

test "self-oscillation stays bounded" {
    var v = Voice.init(48000);
    v.setPitch(3, 0);
    for (0..9600) |_| _ = v.process(2700, 4095, 0, 0, 4095, 4095);
    v.waveform = .mute;
    var peak: f32 = 0;
    for (0..48000) |_| {
        _ = v.process(2700, 4095, 0, 0, 4095, 4095);
        peak = @max(peak, @abs(v.ladder[3]));
    }
    try std.testing.expect(peak > 0.05 and peak < 4.0);
}
