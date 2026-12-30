// Actual programmable ADSR trace used by transistor-level voice co-simulation.
`timescale 1ns/1ps
module adsr_trace_tb;
 reg clk=0,rst=1;always #50 clk=~clk;
 reg [5:0] gate=0;
 wire [71:0] levels;
 voice_adsr dut(.clk(clk),.rst(rst),.gate(gate),
   .parameter_index(),.attack_rate(24'd33546),.decay_rate(24'd1677),
   .release_rate(24'd16773),.sustain(12'd3071),.levels(levels));
 string trace_path;
 integer trace_file;reg [11:0] previous=12'hfff;
 initial begin
   if(!$value$plusargs("trace=%s",trace_path)) $fatal(1,"trace path required");
   trace_file=$fopen(trace_path,"w");if(!trace_file)$fatal(1,"cannot open trace");
   $fdisplay(trace_file,"time_ns,level0");$fdisplay(trace_file,"0,0");
   #225;rst=0;
   #1999800;gate=1;
   #28000000;gate=0;
   #12000000;
   if(levels!==0)$fatal(1,"ADSR release did not finish");
   $fclose(trace_file);$finish;
 end
 always @(negedge clk) if(!rst && levels[11:0]!==previous) begin
   $fdisplay(trace_file,"%0d,%0d",$time,levels[11:0]);previous=levels[11:0];
 end
endmodule
