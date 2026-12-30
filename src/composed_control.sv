`default_nettype none
module composed_control #(
    parameter integer CLOCK_HZ = 10000000
)(input wire clk, rst,
  input wire spi_cs_n, spi_sclk, spi_mosi,
  output wire spi_miso, spi_miso_oe,
  output reg [11:0] vcf_cv0, vcf_cv1, vcf_cv2, vcf_cv3, vcf_cv4, vcf_cv5,
  output wire [5:0] gate, output wire [11:0] vol,
  output wire [71:0] envelope,resonance, output wire [11:0] waveform, filter_mode,
  output reg [71:0] damping,   // resonance * modulated cutoff / 4096, to the damping DACs
  output wire [95:0] pitch_override,
 input wire [5:0] osc_feedback,output wire [17:0] pitch_octave,
 output wire [71:0] pitch_fine);
 wire [89:0] active_state;
 wire [11:0] measurement_control;
 wire [191:0] measurement_status;
  voice_tuning #(.SETTLE_CYCLES(CLOCK_HZ/1000)) tuning(.clk(clk),.rst(rst),
   .pitch_override(pitch_override),
  .measurement_control(measurement_control),.osc_feedback(osc_feedback),
  .octave(pitch_octave),.fine(pitch_fine),.measurement_status(measurement_status));
  wire [3:0] parameter_index;
  wire [23:0] attack_rate,decay_rate,release_rate;
  wire [11:0] sustain;
  // One time-shared engine runs all twelve envelopes: amp envelopes 0-5 and
  // an independent filter envelope per voice (6-11), on the same gates.
  wire [71:0] filter_envelope;
  wire [77:0] filter_amount;
  voice_adsr #(.CLOCK_HZ(CLOCK_HZ),.VOICES(12)) envelopes(.clk(clk),.rst(rst),.gate({gate,gate}),
    .parameter_index(parameter_index),.attack_rate(attack_rate),.decay_rate(decay_rate),
    .release_rate(release_rate),.sustain(sustain),
    .levels({filter_envelope,envelope}));
  wire write_valid, commit_valid;
  wire [15:0] address;
  wire [31:0] write_data, read_data;
  spi_control spi(.clk(clk),.rst(rst),.cs_n(spi_cs_n),.sclk(spi_sclk),.mosi(spi_mosi),
    .miso(spi_miso),.miso_oe(spi_miso_oe),.write_valid(write_valid),
    .commit_valid(commit_valid),.address(address),.write_data(write_data),.read_data(read_data));
  voice_registers #(.CAPABILITIES(7)) registers(.clk(clk),.rst(rst),.write_valid(write_valid),
    .commit_valid(commit_valid),.address(address),.write_data(write_data),
    .read_data(read_data),.active_state(active_state),.parameter_index(parameter_index),.attack_rate(attack_rate),
    .decay_rate(decay_rate),.release_rate(release_rate),.sustain(sustain),
    .resonance(resonance),.waveform(waveform),.filter_mode(filter_mode),.pitch_override(pitch_override),
    .measurement_control(measurement_control),
    .filter_amount(filter_amount),.measurement_status(measurement_status));
  assign gate = active_state[72 +: 6];
  assign vol = active_state[78 +: 12];
  // Cutoff + amount*envelope/4096, clamped to the 12-bit DAC. One shared
  // multiplier visits a voice every other clock, so each cutoff refreshes
  // every twelve clocks, far faster than the 10 us envelope tick. On the
  // clock between, the same multiplier scales the voice's damping DAC code by
  // its modulated cutoff: the ladder's resonance gain is the damping/cutoff
  // current ratio, so resonance stays put as the cutoff sweeps.
  reg [2:0] mod_voice;
  reg scale_phase;
  wire [11:0] base_cutoff = active_state[mod_voice*12 +: 12];
  wire [11:0] cutoffs [6];
  assign cutoffs[0] = vcf_cv0; assign cutoffs[1] = vcf_cv1; assign cutoffs[2] = vcf_cv2;
  assign cutoffs[3] = vcf_cv3; assign cutoffs[4] = vcf_cv4; assign cutoffs[5] = vcf_cv5;
  wire signed [12:0] factor_a = scale_phase ? $signed({1'b0, resonance[mod_voice*12 +: 12]})
                                            : $signed(filter_amount[mod_voice*13 +: 13]);
  wire [11:0] factor_b = scale_phase ? cutoffs[mod_voice] : filter_envelope[mod_voice*12 +: 12];
  wire signed [25:0] product = factor_a * $signed({1'b0, factor_b});
  wire signed [14:0] modulated = $signed({3'b0, base_cutoff}) + 15'(product >>> 12);
  wire [11:0] clamped = modulated < 0 ? 12'd0 : modulated > 15'sd4095 ? 12'hfff : modulated[11:0];
  always @(posedge clk) begin
    if (rst) begin
      mod_voice <= 0;
      scale_phase <= 0;
      {vcf_cv0, vcf_cv1, vcf_cv2, vcf_cv3, vcf_cv4, vcf_cv5} <= 0;
      damping <= 0;
    end else begin
      scale_phase <= !scale_phase;
      if (scale_phase) begin
        mod_voice <= mod_voice == 5 ? 3'd0 : mod_voice + 1'b1;
        damping[mod_voice*12 +: 12] <= product[23:12];
      end else
        case (mod_voice)
          0: vcf_cv0 <= clamped;
          1: vcf_cv1 <= clamped;
          2: vcf_cv2 <= clamped;
          3: vcf_cv3 <= clamped;
          4: vcf_cv4 <= clamped;
          default: vcf_cv5 <= clamped;
        endcase
    end
  end
endmodule
`default_nettype wire
