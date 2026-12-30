// Digital smoke-test model ONLY. Not an analog implementation.
`default_nettype none
// Synthesizable stand-in for the analog 6-voice macro.
// Mixes 6 square VCOs (freq from CV) -> crude PWM on bidir-free internal
// wires. Proves digital flow; has zero analog fidelity on purpose.
module voice6_analog (
    input  wire clk, input wire rst,
    input  wire [11:0] vcf_cv0, vcf_cv1, vcf_cv2, vcf_cv3, vcf_cv4, vcf_cv5,
    input  wire [5:0] gate, input wire [11:0] vol,
`ifdef USE_POWER_PINS
    inout wire VDD, VSS,
`endif
    input wire [71:0] envelope,damping,
    input wire [11:0] waveform, filter_mode,
    input wire [17:0] pitch_octave,input wire [71:0] pitch_fine,
    output wire [5:0] osc_feedback,
    inout wire iref, vref,
    inout wire audio_l, audio_r
);
  wire [5:0] osc;
  vco_stub v0 (.clk(clk), .rst(rst), .cv({pitch_octave[0+:3],pitch_fine[3+:9]}), .gate(1'b1), .out(osc[0]));
  vco_stub v1 (.clk(clk), .rst(rst), .cv({pitch_octave[3+:3],pitch_fine[15+:9]}), .gate(1'b1), .out(osc[1]));
  vco_stub v2 (.clk(clk), .rst(rst), .cv({pitch_octave[6+:3],pitch_fine[27+:9]}), .gate(1'b1), .out(osc[2]));
  vco_stub v3 (.clk(clk), .rst(rst), .cv({pitch_octave[9+:3],pitch_fine[39+:9]}), .gate(1'b1), .out(osc[3]));
  vco_stub v4 (.clk(clk), .rst(rst), .cv({pitch_octave[12+:3],pitch_fine[51+:9]}), .gate(1'b1), .out(osc[4]));
  vco_stub v5 (.clk(clk), .rst(rst), .cv({pitch_octave[15+:3],pitch_fine[63+:9]}), .gate(1'b1), .out(osc[5]));
  assign osc_feedback=osc;
  wire [5:0] audible=osc & gate;
  // Stub frequency follows {octave, fine[11:3]}: a smoke-test law, not
  // calibrated pitch.
  // crude mixer: majority vote (real mixer is analog summing opamp)
  wire [2:0] sum = audible[0] + audible[1] + audible[2] + audible[3] + audible[4] + audible[5];
  assign audio_l = (sum >= 3);
  assign audio_r = (sum >= 3);
  wire _u = &{vcf_cv0[0], vcf_cv1[0], vcf_cv2[0], vcf_cv3[0], vcf_cv4[0], vcf_cv5[0], vol[0]};
endmodule

module vco_stub (input wire clk, input wire rst, input wire [11:0] cv, input wire gate, output reg out);
  reg [11:0] ph;
  always_ff @(posedge clk or posedge rst)
    if (rst) begin ph <= '0; out <= 0; end
    else if (gate) begin ph <= ph + (cv[11:4] + 8'd1); out <= ph[11]; end
    else out <= 0;
endmodule


`default_nettype wire
