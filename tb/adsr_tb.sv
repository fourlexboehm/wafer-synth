`timescale 1ns/1ps
module adsr_tb;
 reg clk=0,rst=1;
 always #50 clk=~clk;
 reg [5:0] gate=0;
 reg [143:0] attack_rate={6{24'd167732}},decay_rate={6{24'd83866}},release_rate={6{24'd167732}};
 reg [71:0] sustain={6{12'd2048}};
 wire [71:0] levels;
 wire [2:0] parameter_index;
 voice_adsr dut(.clk(clk),.rst(rst),.gate(gate),.parameter_index(parameter_index),
   .attack_rate(attack_rate[parameter_index*24+:24]),
   .decay_rate(decay_rate[parameter_index*24+:24]),
   .release_rate(release_rate[parameter_index*24+:24]),
   .sustain(sustain[parameter_index*12+:12]),.levels(levels));
 task ticks(input integer count);
   repeat(count*100) @(negedge clk);
 endtask
 initial begin
   repeat(5) @(negedge clk);rst=0;
   gate=1;ticks(50);
   if(levels[11:0]<2000 || levels[11:0]>2100 || levels[71:12]!=0) $fatal(1,"attack midpoint or isolation");
   ticks(50);if(levels[11:0]!=4095) $fatal(1,"attack duration");
   ticks(110);if(levels[11:0]!=2048) $fatal(1,"decay/sustain target");
   ticks(20);if(levels[11:0]!=2048) $fatal(1,"sustain hold");
   gate=0;ticks(25);
   if(levels[11:0]<1000 || levels[11:0]>1100) $fatal(1,"release slope");
   gate=1;@(negedge clk);
   if(levels[11:0]<1000 || levels[11:0]>1100) $fatal(1,"retrigger jumped");
   ticks(80);if(levels[11:0]<3900) $fatal(1,"retrigger attack");
   gate=0;ticks(105);if(levels!=0) $fatal(1,"release completion");
   // Zero rates mean immediate stage, not stuck envelope; independent voice 5.
   attack_rate[143:120]=0;decay_rate[143:120]=0;release_rate[143:120]=0;
   sustain[71:60]=1234;gate=32;ticks(3);
   if(levels[71:60]!=1234 || levels[59:0]!=0) $fatal(1,"instant stages or isolation");
   sustain[71:60]=2345;ticks(1);if(levels[71:60]!=2345) $fatal(1,"live sustain edit");
   gate=0;ticks(2);if(levels!=0) $fatal(1,"instant release");
   // Release during attack and retrigger during decay.
   gate=2;ticks(20);gate=0;ticks(22);if(levels!=0) $fatal(1,"early note-off");
   gate=4;ticks(130);gate=0;@(negedge clk);gate=4;@(negedge clk);
   ticks(16);if(levels[35:24]<4050) $fatal(1,"decay retrigger");
   rst=1;@(negedge clk);if(levels!=0) $fatal(1,"reset");
   $display("PASS: ADSR timing, sustain, release slope, retrigger, early note-off, zero rates, edits and isolation");$finish;
 end
 initial begin #20000000;$fatal(1,"ADSR timeout");end
endmodule
