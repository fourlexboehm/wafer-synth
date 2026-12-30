// Recorded host SPI firmware transactions -> actual six-voice control traces.
`timescale 1ns/1ps
module spi_sequence_tb;
 reg clk=0,rst=0,cs=0,sclk=0,mosi=0;
 // Raise reset and CS with real edges: the SPI shift logic resets on them.
 initial begin #1 rst=1; cs=1; end
 always #50 clk=~clk;
 wire [71:0] envelopes,dampings,fines;
 wire [17:0] octaves;
 wire [95:0] raw;
 wire [11:0] waves;
 wire [5:0] gates;
 wire [11:0] cuts[0:5];
 composed_control dut(.clk(clk),.rst(rst),.spi_cs_n(cs),.spi_sclk(sclk),.spi_mosi(mosi),
  .osc_feedback(6'b0),
  .envelope(envelopes),.damping(dampings),.pitch_fine(fines),.pitch_octave(octaves),
  .pitch_override(raw),.waveform(waves),.gate(gates),
  .vcf_cv0(cuts[0]),.vcf_cv1(cuts[1]),.vcf_cv2(cuts[2]),.vcf_cv3(cuts[3]),.vcf_cv4(cuts[4]),.vcf_cv5(cuts[5]));
 task transfer(input [63:0] frame);
 begin
  cs=0;repeat(8)@(negedge clk);
  for(integer k=63;k>=0;k=k-1)begin
   mosi=frame[k];repeat(8)@(negedge clk);sclk=1;
   repeat(8)@(negedge clk);sclk=0;
  end
  repeat(8)@(negedge clk);cs=1;repeat(8)@(negedge clk);
 end
 endtask
 string tape_path,trace_path;
 integer tape,trace,scan;
 reg [63:0] due_ns,frame,stop_ns;
 reg [54:0] previous[0:5];
 initial begin
  if(!$value$plusargs("tape=%s",tape_path) || !$value$plusargs("trace=%s",trace_path) ||
     !$value$plusargs("stop_ns=%d",stop_ns))$fatal(1,"tape, trace and stop_ns required");
  tape=$fopen(tape_path,"r");trace=$fopen(trace_path,"w");
  if(!tape || !trace)$fatal(1,"file open failed");
  $fdisplay(trace,"time_ns,voice,envelope,fine,octave,cutoff,damping,waveform,gate,raw_enable");
  for(integer v=0;v<6;v=v+1)previous[v]='1;
  repeat(5)@(negedge clk);rst=0;
  while(!$feof(tape))begin
   scan=$fscanf(tape,"%d %h\n",due_ns,frame);
   if(scan!=2)$fatal(1,"invalid transaction tape");
   if($time>due_ns)$fatal(1,"SPI transaction scheduling overlap");
   #(due_ns-$time);transfer(frame);
  end
  if($time>stop_ns)$fatal(1,"stop time precedes last transaction");
  #(stop_ns-$time);
  if(gates!==0 || envelopes!==0)$fatal(1,"release incomplete at end of tape");
  $fclose(tape);$fclose(trace);$display("PASS: six-voice firmware SPI tape and completed release");$finish;
 end
 always @(negedge clk)if(!rst)begin
  for(integer v=0;v<6;v=v+1)begin
   if(previous[v]!=={envelopes[v*12+:12],fines[v*12+:12],octaves[v*3+:3],cuts[v],dampings[v*12+:12],waves[v*2+:2],gates[v],raw[v*16+15]})begin
    previous[v]={envelopes[v*12+:12],fines[v*12+:12],octaves[v*3+:3],cuts[v],dampings[v*12+:12],waves[v*2+:2],gates[v],raw[v*16+15]};
    $fdisplay(trace,"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",$time,v,envelopes[v*12+:12],fines[v*12+:12],octaves[v*3+:3],cuts[v],dampings[v*12+:12],waves[v*2+:2],gates[v],raw[v*16+15]);
   end
  end
 end
endmodule
