// SPI-staged ADSR trace for physical envelope-DAC/voice co-simulation.
`timescale 1ns/1ps
module spi_voice_trace_tb;
 reg clk=0,rst=0,cs=0,sclk=0,mosi=0;
 // Raise reset and CS with real edges: the SPI shift logic resets on them.
 initial begin #1 rst=1; cs=1; end
 always #50 clk=~clk;
 wire [71:0] envelope;
 wire [5:0] gate;
 wire [71:0] resonance;
 wire [11:0] cutoff;
 wire [2:0] pitch_octave;wire [11:0] pitch_fine;
 wire [17:0] pitch_octaves;wire [71:0] pitch_fines;
 assign pitch_octave=pitch_octaves[2:0];assign pitch_fine=pitch_fines[11:0];
 composed_control dut(.clk(clk),.rst(rst),
  .spi_cs_n(cs),.spi_sclk(sclk),.spi_mosi(mosi),
  .envelope(envelope),.resonance(resonance),.gate(gate),.vcf_cv0(cutoff),
  .osc_feedback(6'b0),.pitch_octave(pitch_octaves),.pitch_fine(pitch_fines));
 task transfer(input [63:0] frame);
  begin
   cs=0;repeat(8) @(negedge clk);
   for(integer k=63;k>=0;k=k-1) begin
    mosi=frame[k];repeat(8) @(negedge clk);sclk=1;
    repeat(8) @(negedge clk);sclk=0;
   end
   repeat(8) @(negedge clk);cs=1;repeat(8) @(negedge clk);
  end
 endtask
 task wr(input [7:0] a,input [31:0] d);transfer({8'h02,a,16'b0,d});endtask
 task wr2(input [7:0] a,input [31:0] d);transfer({8'h02,a,8'h02,8'h00,d});endtask // envelope sets
 task commit;transfer(64'h0300000000000000);endtask
 string path,filter_path,pitch_path;integer pf=0;reg pitch_mode=0;reg [14:0] previous_pitch=15'h7fff;integer f,ff=0;reg filter_mode=0;reg [23:0] previous_filter=24'hffffff;reg [11:0] previous=12'hfff;
 initial begin
  if(!$value$plusargs("trace=%s",path))$fatal(1,"trace required");
  f=$fopen(path,"w");if(!f)$fatal(1,"cannot open trace");
  if($value$plusargs("filtertrace=%s",filter_path))begin
   filter_mode=1;ff=$fopen(filter_path,"w");if(!ff)$fatal(1,"filter trace required");
   $fdisplay(ff,"time_ns,cutoff,resonance");$fdisplay(ff,"0,0,0");
  end
  if($value$plusargs("pitchtrace=%s",pitch_path))begin
   pitch_mode=1;pf=$fopen(pitch_path,"w");if(!pf)$fatal(1,"pitch trace required");
   $fdisplay(pf,"time_ns,octave,fine");$fdisplay(pf,"0,0,0");
  end
  $fdisplay(f,"time_ns,level0");$fdisplay(f,"0,0");
  repeat(5)@(negedge clk);rst=0;
  if(pitch_mode)wr(70,16'hbae9);wr(8,filter_mode ? 450:2048);if(filter_mode)wr(69,3949);wr2(0,33546);wr2(1,6710);wr2(2,3071);wr2(3,16773);
  wr(17,4095);wr(16,1);
  if(gate!==0 || envelope!==0)$fatal(1,"staging leaked");
  #1000000;commit();#2000; // one cutoff-modulator pass
  if(pitch_mode && {pitch_octave,pitch_fine}!=={3'd3,12'd2793})$fatal(1,"raw pitch commit failed");
  if(cutoff!==(filter_mode ? 450:2048) || gate!==1)$fatal(1,"SPI commit failed");
  if(filter_mode)begin
   #13000000;if(pitch_mode)wr(70,16'hc000); wr(8,900);wr(69,3802);
   // Cutoff stages; resonance is live (capability bit4).
   if(cutoff!==450 || resonance[11:0]!==3802)$fatal(1,"cutoff staging leaked or resonance not live");
   commit();#2000;if(cutoff!==900 || resonance[11:0]!==3802)$fatal(1,"filter commit failed");
   #6000000;if(pitch_mode)wr(70,16'hbae9); wr(69,3933);commit();#2000;
   if(cutoff!==900 || resonance[11:0]!==3933)$fatal(1,"resonance commit failed");
   #6000000;
  end else #26000000;
  if(envelope[11:0]!==3071 || envelope[71:12]!==0)$fatal(1,"sustain/isolation failed");
  wr(16,0);commit();
  #14000000;
  if(envelope!==0 || gate!==0)$fatal(1,"release/mute failed");
  if(pf)$fclose(pf);if(ff)$fclose(ff);$fclose(f);$display("PASS: SPI-staged note and ADSR trace");$finish;
 end
 always @(negedge clk)if(!rst && envelope[11:0]!==previous)begin
  $fdisplay(f,"%0d,%0d",$time,envelope[11:0]);previous=envelope[11:0];
 end
 always @(negedge clk)if(filter_mode && !rst && {cutoff,resonance[11:0]}!==previous_filter)begin
  $fdisplay(ff,"%0d,%0d,%0d",$time,cutoff,resonance[11:0]);previous_filter={cutoff,resonance[11:0]};
 end
 always @(negedge clk)if(pitch_mode && !rst && {pitch_octave,pitch_fine}!==previous_pitch)begin
  $fdisplay(pf,"%0d,%0d,%0d",$time,pitch_octave,pitch_fine);previous_pitch={pitch_octave,pitch_fine};
 end
 initial begin #50000000;$fatal(1,"trace timeout");end
endmodule
