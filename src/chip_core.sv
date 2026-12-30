// wafer-synth core: SPI control plus the voice6_analog subsystem
// (six voice hard macros, shared bias/mixer macro and their drivers).
// tb/ replaces voice6_analog with a digital smoke-test model.
//
// SPI arrives on east-edge bidir pads (pad map in chip_top). Analog pads:
//   analog[0] AUDIO_L/mono, analog[1] AUDIO_R,
//   analog[2] IREF (external ~390 kOhm to VSS sets the 10 uA bias), analog[3] VREF 2.5 V

`default_nettype none

module chip_core #(
    parameter CLOCK_HZ = 10000000
) (
`ifdef USE_POWER_PINS
    inout wire VDD, inout wire VSS,
`endif
    input  wire clk,
    input  wire rst_n,
    input  wire spi_cs_n, spi_sclk, spi_mosi,
    output wire spi_miso, spi_miso_oe,
    inout  wire [3:0] analog
);

  // reset: assert async, release sync
  (* async_reg = "true" *) logic [1:0] rst_sync;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) rst_sync <= 2'b11;
    else rst_sync <= {rst_sync[0], 1'b0};
  wire rst = rst_sync[1];

  // Analog control words.
  wire [11:0] vcf_cv [6];
  wire [5:0] gate;
  wire [11:0] mix_vol;
  wire [71:0] envelope,resonance,damping;
  wire [11:0] waveform, filter_mode;
  wire [95:0] pitch_override;
  wire [17:0] pitch_octave;
  wire [71:0] pitch_fine;
  wire [5:0] osc_feedback;
  composed_control #(.CLOCK_HZ(CLOCK_HZ)) i_control (
      .clk(clk), .rst(rst),
      .spi_cs_n(spi_cs_n), .spi_sclk(spi_sclk), .spi_mosi(spi_mosi),
      .spi_miso(spi_miso), .spi_miso_oe(spi_miso_oe),
      .vcf_cv0(vcf_cv[0]), .vcf_cv1(vcf_cv[1]), .vcf_cv2(vcf_cv[2]),
      .vcf_cv3(vcf_cv[3]), .vcf_cv4(vcf_cv[4]), .vcf_cv5(vcf_cv[5]),
      .envelope(envelope), .resonance(resonance), .damping(damping), .waveform(waveform), .filter_mode(filter_mode),
      .pitch_override(pitch_override),.pitch_octave(pitch_octave),.pitch_fine(pitch_fine),
      .osc_feedback(osc_feedback),
      .gate(gate), .vol(mix_vol)
  );

  // ---- separate analog hard-macro boundary ----
  // Direct coarse/fine pitch codes and internal oscillator feedback.
  voice6_analog i_analog (
`ifdef USE_POWER_PINS
      .VDD(VDD), .VSS(VSS),
`endif
      .iref(analog[2]), .vref(analog[3]),
      .clk(clk), .rst(rst),
      .vcf_cv0(vcf_cv[0]), .vcf_cv1(vcf_cv[1]), .vcf_cv2(vcf_cv[2]),
      .vcf_cv3(vcf_cv[3]), .vcf_cv4(vcf_cv[4]), .vcf_cv5(vcf_cv[5]),
      .gate(gate), .vol(mix_vol),
      .envelope(envelope), .damping(damping), .waveform(waveform), .filter_mode(filter_mode),
      .pitch_octave(pitch_octave),.pitch_fine(pitch_fine),.osc_feedback(osc_feedback),
      .audio_l(analog[0]), .audio_r(analog[1])
  );

endmodule

`default_nettype wire
