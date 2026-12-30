// One voice's control words -> the synth_voice macro's 5 V switch controls.
// Every control is a registered bit (the macro inverts it locally for the
// complementary switch): the four 12-bit DAC
// codes, the one-hot octave and waveform selects and the envelope/filter
// current enables. The damping code (resonance scaled by the modulated
// cutoff) biases the ladder's resonance OTA. Registering the decoded vector keeps
// the comparators and one-hot decode from glitching DAC or mirror switches.
`default_nettype none
module voice_analog_drive (
    input  wire clk, rst,
    input  wire [11:0] fine, envelope, cutoff, damping,
    input  wire [2:0] octave,
    input  wire [1:0] waveform, filter_mode,
    output wire [11:0] pf, ev, ct, dp,
    output wire [7:0] o,
    output wire [3:0] w,
    output wire enven, filteren,
    output wire [2:0] fm,           // one-hot filter output: LP, BP, HP
    output wire vrst
);
  // Filter mode 1 = BP, 2 = HP; 0 and 3 select LP.
  wire [2:0] mode = filter_mode == 1 ? 3'b010 : filter_mode == 2 ? 3'b100 : 3'b001;
  wire [64:0] decoded = {fine, envelope, cutoff, damping,
                         8'b1 << octave, 4'b1 << waveform,
                         |envelope, |cutoff, mode};
  // Reset value is the decode of all-zero controls: codes 0, octave/waveform
  // 0 selected, both current outputs disabled, LP.
  localparam [64:0] RESET = {48'd0, 8'b1, 4'b1, 2'b00, 3'b001};
  reg [64:0] held;
  reg reset_held;
  always_ff @(posedge clk)
    if (rst) begin held <= RESET; reset_held <= 1'b1; end
    else begin held <= decoded; reset_held <= 1'b0; end
  assign {pf, ev, ct, dp, o, w, enven, filteren, fm} = held;
  assign vrst = reset_held;
endmodule
`default_nettype wire
