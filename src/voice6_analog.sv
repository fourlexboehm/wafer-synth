// Analog subsystem: six synth_voice hard macros, the shared synth_common
// macro (bias, VCO thresholds, stereo mixer) and the per-voice 5 V drivers.
// synth_voice/synth_common are generated hard macros (make analog-macro-*;
// blackbox views in build/layout/macros/). tb/voice6_analog_model.sv replaces
// this module in digital simulation; do not compile both.
// Not yet in the analog path: gate and master volume.
`default_nettype none
module voice6_analog (
`ifdef USE_POWER_PINS
    inout wire VDD, VSS,
`endif
    input wire clk, rst,
    input wire [11:0] vcf_cv0, vcf_cv1, vcf_cv2, vcf_cv3, vcf_cv4, vcf_cv5,
    input wire [5:0] gate,
    input wire [11:0] vol,
    input wire [71:0] envelope,damping,
    input wire [11:0] waveform, filter_mode,
    input wire [17:0] pitch_octave,input wire [71:0] pitch_fine,
    output wire [5:0] osc_feedback,
    inout wire iref, vref,
    inout wire audio_l, audio_r
);
  wire [11:0] cutoff [6];
  assign cutoff[0] = vcf_cv0; assign cutoff[1] = vcf_cv1; assign cutoff[2] = vcf_cv2;
  assign cutoff[3] = vcf_cv3; assign cutoff[4] = vcf_cv4; assign cutoff[5] = vcf_cv5;

  // Shared analog lines from synth_common to every voice.
  wire low, high, nbias, pbias;
  wire [5:0] voice_out;

  for (genvar v = 0; v < 6; v++) begin : voice
    wire [11:0] pf, ev, ct, dp;
    wire [7:0] o;
    wire [3:0] w;
    wire [2:0] fm;
    wire enven, filteren, vrst;
    voice_analog_drive driver (
        .clk(clk), .rst(rst),
        .fine(pitch_fine[v*12 +: 12]), .envelope(envelope[v*12 +: 12]),
        .cutoff(cutoff[v]), .damping(damping[v*12 +: 12]),
        .octave(pitch_octave[v*3 +: 3]), .waveform(waveform[v*2 +: 2]),
        .filter_mode(filter_mode[v*2 +: 2]),
        .pf(pf), .ev(ev), .ct(ct), .dp(dp), .o(o), .w(w),
        .enven(enven), .filteren(filteren), .fm(fm),
        .vrst(vrst));
    synth_voice macro (
`ifdef USE_POWER_PINS
        .vdd(VDD), .vss(VSS),
`endif
        .out(voice_out[v]), .q(osc_feedback[v]), .rst(vrst),
        .vref(vref), .low(low), .high(high), .nbias(nbias), .pbias(pbias),
        .pf0(pf[0]), .pf1(pf[1]), .pf2(pf[2]),
        .pf3(pf[3]), .pf4(pf[4]), .pf5(pf[5]),
        .pf6(pf[6]), .pf7(pf[7]), .pf8(pf[8]),
        .pf9(pf[9]), .pf10(pf[10]), .pf11(pf[11]),
        .ev0(ev[0]), .ev1(ev[1]), .ev2(ev[2]),
        .ev3(ev[3]), .ev4(ev[4]), .ev5(ev[5]),
        .ev6(ev[6]), .ev7(ev[7]), .ev8(ev[8]),
        .ev9(ev[9]), .ev10(ev[10]), .ev11(ev[11]),
        .ct0(ct[0]), .ct1(ct[1]), .ct2(ct[2]),
        .ct3(ct[3]), .ct4(ct[4]), .ct5(ct[5]),
        .ct6(ct[6]), .ct7(ct[7]), .ct8(ct[8]),
        .ct9(ct[9]), .ct10(ct[10]), .ct11(ct[11]),
        .dp0(dp[0]), .dp1(dp[1]), .dp2(dp[2]),
        .dp3(dp[3]), .dp4(dp[4]), .dp5(dp[5]),
        .dp6(dp[6]), .dp7(dp[7]), .dp8(dp[8]),
        .dp9(dp[9]), .dp10(dp[10]), .dp11(dp[11]),
        .o0(o[0]), .o1(o[1]), .o2(o[2]), .o3(o[3]),
        .o4(o[4]), .o5(o[5]), .o6(o[6]), .o7(o[7]),
        .w0(w[0]), .w1(w[1]), .w2(w[2]), .w3(w[3]),
        .enven(enven), .filteren(filteren),
        .fm0(fm[0]), .fm1(fm[1]), .fm2(fm[2]));
  end

  synth_common common (
`ifdef USE_POWER_PINS
      .vdd(VDD), .vss(VSS),
`endif
      .v0(voice_out[0]), .v1(voice_out[1]), .v2(voice_out[2]),
      .v3(voice_out[3]), .v4(voice_out[4]), .v5(voice_out[5]),
      .left(audio_l), .right(audio_r), .iref(iref), .vref(vref),
      .low(low), .high(high), .nbias(nbias), .pbias(pbias));

  logic _unused;
  assign _unused = &{1'b0, gate, vol};
endmodule
`default_nettype wire
