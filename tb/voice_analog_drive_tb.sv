// Drive decode against the render_six mapping, reset state.
`timescale 1ns/1ps
module voice_analog_drive_tb;
 reg clk=0,rst=1;
 always #50 clk=~clk;
 reg [11:0] fine=0,envelope=0,cutoff=0,damping=0;
 reg [2:0] octave=0;
 reg [1:0] waveform=0,filter_mode=0;
 wire [11:0] pf,ev,ct,dp;
 wire [7:0] o;
 wire [3:0] w;
 wire enven,filteren,vrst;
 wire [2:0] fm;
 voice_analog_drive dut(.clk(clk),.rst(rst),.fine(fine),.envelope(envelope),.cutoff(cutoff),
  .damping(damping),.octave(octave),.waveform(waveform),.filter_mode(filter_mode),.pf(pf),.ev(ev),
  .ct(ct),.dp(dp),.o(o),.w(w),.enven(enven),
  .filteren(filteren),.fm(fm),.vrst(vrst));
 task check(input [11:0] f,e,c,r,input [2:0] oc,input [1:0] wv,input reset);
 begin
  if(pf!==f || ev!==e || ct!==c || dp!==r) $fatal(1,"DAC codes");
  if(o!==8'b1<<oc || w!==4'b1<<wv) $fatal(1,"one-hot selects");
  if(enven!==(e!=0) || filteren!==(c!=0)) $fatal(1,"current enables");
  if(vrst!==reset) $fatal(1,"oscillator reset");
  if(fm!==(reset || filter_mode==0 || filter_mode==3 ? 3'b001 : filter_mode==1 ? 3'b010 : 3'b100)) $fatal(1,"filter mode");
 end
 endtask
 initial begin
  fine=12'habc;envelope=7;cutoff=9;damping=5;octave=5;waveform=3;
  repeat(2)@(posedge clk);#1 check(0,0,0,0,0,0,1);
  rst=0;
  // Inputs are synchronous: outputs follow one clock later, never earlier.
  @(posedge clk);#1 check(12'habc,7,9,5,5,3,0);
  for(integer k=0;k<2000;k=k+1)begin
   @(negedge clk);
   {fine,envelope,cutoff,damping}=k<4 ? 0:{$random,$random};
   if(k%7==0)envelope=0; if(k%11==0)cutoff=0;
   octave=$random;waveform=$random;filter_mode=$random;
   #1 if(pf===fine && fine!==dut.held[64:53]) $fatal(1,"unregistered path");
   @(posedge clk);#1 check(fine,envelope,cutoff,damping,octave,waveform,0);
  end
  $display("PASS: voice drive codes, one-hot selects, enables, filter mode and reset");$finish;
 end
endmodule
