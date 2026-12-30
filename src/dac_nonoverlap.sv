// Reusable synchronous break-before-make controls for independent DAC switches.
// Inputs must be synchronous; physical 5 V drivers/skew still require signoff.
`default_nettype none
module dac_nonoverlap #(parameter integer CHANNELS=12, DEAD_CYCLES=2)(
 input wire clk,rst,input wire [CHANNELS-1:0] desired,
 output reg [CHANNELS-1:0] high_enable,low_enable,
 output wire [CHANNELS-1:0] high_enable_n,low_enable_n);
 localparam integer CW=(DEAD_CYCLES>1)?$clog2(DEAD_CYCLES):1;
 reg [CHANNELS-1:0] pending;
 reg [CW-1:0] remaining[0:CHANNELS-1];
 assign high_enable_n=~high_enable;
 assign low_enable_n=~low_enable;
 always @(posedge clk) begin
  for(integer i=0;i<CHANNELS;i=i+1) begin
   if(rst) begin
    pending[i]<=0;remaining[i]<=CW'(DEAD_CYCLES-1);
    high_enable[i]<=0;low_enable[i]<=0;
   end else if(desired[i]!=pending[i]) begin
    pending[i]<=desired[i];remaining[i]<=CW'(DEAD_CYCLES-1);
    high_enable[i]<=0;low_enable[i]<=0;
   end else if(remaining[i]!=0) begin
    remaining[i]<=remaining[i]-1'b1;
    high_enable[i]<=0;low_enable[i]<=0;
   end else begin high_enable[i]<=pending[i];low_enable[i]<=~pending[i];end
  end
 end
`ifndef SYNTHESIS
 initial if(CHANNELS<1 || DEAD_CYCLES<1) $fatal(1,"positive channel/dead-time parameters required");
`endif
endmodule
`default_nettype wire
