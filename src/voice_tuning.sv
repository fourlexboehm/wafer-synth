// Raw pitch codes and measurement bank. Host must write raw pitch before opening
// a gate; with raw override disabled, physical coarse/fine outputs are zero.
`default_nettype none
module voice_tuning #(parameter integer SETTLE_CYCLES=10000)(input wire clk,rst,
 input wire [95:0] pitch_override,
 input wire [11:0] measurement_control,input wire [5:0] osc_feedback,
 output wire [17:0] octave,output wire [71:0] fine,
 output wire [191:0] measurement_status);
 wire [5:0] enable,request_phase,restart;
 for(genvar v=0;v<6;v=v+1)begin: voices
  wire use_raw=pitch_override[v*16+15];
  wire [14:0] code={octave[v*3+:3],fine[v*12+:12]};
  reg [14:0] previous_code;
  always @(posedge clk)if(rst)previous_code<=0;else previous_code<=code;
  assign octave[v*3+:3]=use_raw ? pitch_override[v*16+12+:3]:3'b0;
  assign fine[v*12+:12]=use_raw ? pitch_override[v*16+:12]:12'b0;
  assign enable[v]=measurement_control[v*2];
  assign request_phase[v]=measurement_control[v*2+1];
  assign restart[v]=code!=previous_code;
 end
 osc_measure #(.VOICES(6),.SETTLE_CYCLES(SETTLE_CYCLES)) meter(.clk(clk),.rst(rst),
  .enable(enable),.request_phase(request_phase),.restart(restart),.osc_async(osc_feedback),
  .status(measurement_status));
endmodule
`default_nettype wire
