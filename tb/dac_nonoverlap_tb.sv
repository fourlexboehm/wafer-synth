`timescale 1ns/1ps
module dac_nonoverlap_tb #(parameter integer DEAD=2);
 reg clk=0,rst=1;reg [2:0] desired=0;
 wire [2:0] hi,lo,hin,lon;
 dac_nonoverlap #(.CHANNELS(3),.DEAD_CYCLES(DEAD)) dut(clk,rst,desired,hi,lo,hin,lon);
 always #50 clk=~clk;
 integer age[0:2];reg [2:0] previous=0;integer checked=0;
 always @(posedge clk) begin
  for(integer i=0;i<3;i=i+1) begin
   if(rst) age[i]=0;
   else if(desired[i]!=previous[i]) age[i]=0;
   else age[i]=age[i]+1;
  end
  previous=rst ? 0 : desired;
  #1;
  if((hi&lo)!=0 || hin!=~hi || lon!=~lo) $fatal(1,"unsafe enables/complements");
  for(integer i=0;i<3;i=i+1) begin
   if(rst || age[i]<DEAD) begin if(hi[i] || lo[i]) $fatal(1,"dead time shortened");end
   else if(hi[i]!=desired[i] || lo[i]==desired[i]) $fatal(1,"incorrect re-enable");
  end
  checked=checked+1;
 end
 integer trace;string path;reg [1:0] old=2'b11;
 always @(hi[0] or lo[0]) if((^{hi[0],lo[0]})!==1'bx && {hi[0],lo[0]}!=old) begin
  $fwrite(trace,"%0t %0d %0d\n",$time,hi[0],lo[0]);old={hi[0],lo[0]};
 end
 initial begin
  if(!$value$plusargs("trace=%s",path))path="/tmp/wafer-dac-bbm.txt";
  trace=$fopen(path,"w");
  #125 rst=0;
  #4875 desired=3'b001;
  #15000 desired=0;
  #15000; // The recorded channel remains stable; other channels test restart.
  desired=3'b110;
  #100 desired=3'b010;
  #100 desired=3'b100;
  #600 rst=1;
  #200 rst=0;
  #500;
  $fclose(trace);$display("PASS independent channels, restart, reset, dead time (%0d cycles)",checked);$finish;
 end
endmodule
