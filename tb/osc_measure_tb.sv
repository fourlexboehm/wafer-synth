`timescale 1ns/1ps
module osc_measure_tb;
 reg clk=0,rst=1,enable=0,phase=0,restart=0,osc=0,enable1=0,osc1=0;
 always #5 clk=~clk;
 wire [63:0] statuses;
 wire [31:0] status=statuses[31:0],status1=statuses[63:32];
 // Two voices share the counter; voice 1 runs at 30-cycle periods.
 osc_measure #(.VOICES(2),.COUNTER_BITS(10),.PERIODS(4),.SETTLE_CYCLES(4)) dut(
  .clk(clk),.rst(rst),.enable({enable1,enable}),.request_phase({1'b0,phase}),.restart({1'b0,restart}),
  .osc_async({osc1,osc}),.status(statuses));
 always begin #150 osc1=~osc1; end
 task edge_period;
  begin osc=1;repeat(10)@(negedge clk);osc=0;repeat(10)@(negedge clk);end
 endtask
 initial begin
  repeat(3)@(negedge clk);rst=0;enable=1;
  repeat(10)@(negedge clk);
  repeat(5)edge_period();
  if(status[31:28]!==4'b1000 || status[23:0]!==80 || status[27:24]!==1)
   $fatal(1,"incorrect 4-period measurement %h",status);
  repeat(10)edge_period();
  if(status[23:0]!==80 || status[27:24]!==1)$fatal(1,"one-shot result not held");
  phase=1;repeat(2)@(negedge clk);
  if(status[31] || !status[29] || !status[28])$fatal(1,"request did not clear stale result");
  repeat(5)@(negedge clk);repeat(5)edge_period();
  if(!status[31] || status[23:0]!==80 || status[27:24]!==2)$fatal(1,"fresh request failed");
  restart=1;@(negedge clk);restart=0;repeat(2)@(negedge clk);
  if(status[31])$fatal(1,"code change failed to invalidate measurement");
  repeat(1100)@(negedge clk);
  if(!status[30] || status[31] || status[29])$fatal(1,"missing feedback did not time out");
  phase=0;repeat(7)@(negedge clk);repeat(5)edge_period();
  if(!status[31] || status[30] || status[23:0]!==80)$fatal(1,"timeout recovery failed");
  enable=0;repeat(3)@(negedge clk);
  if(status[31:29]!==0 || status[23:0]!==0)$fatal(1,"disabled measurement not cleared");
  // Queued requests: voice 0 is busy while voice 1 holds the counter, then both
  // complete with their own periods.
  enable1=1;repeat(8)@(negedge clk);enable=1;
  repeat(2)@(negedge clk);
  if(!status1[29] || !status[29])$fatal(1,"queued requests not busy");
  repeat(3)edge_period();
  if(status[31])$fatal(1,"voice 0 measured while voice 1 held the counter");
  repeat(200)@(negedge clk);
  if(!status1[31] || status1[23:0]!==120)$fatal(1,"voice 1 measurement %h",status1);
  repeat(8)edge_period();
  if(!status[31] || status[23:0]!==80)$fatal(1,"queued voice 0 measurement %h",status);
  if(status1[23:0]!==120)$fatal(1,"voice 1 result not held");
  enable=0;enable1=0;repeat(3)@(negedge clk);
  rst=1;repeat(3)@(negedge clk);
  if(statuses!==0)$fatal(1,"reset not clear");
  $display("PASS: oscillator ticks, one-shot hold, request phase, invalidation, timeout, recovery and shared-counter queueing");$finish;
 end
 initial begin #100000;$fatal(1,"meter test timeout");end
endmodule
