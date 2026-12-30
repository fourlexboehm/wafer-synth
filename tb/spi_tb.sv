`timescale 1ns/1ps
module spi_tb;
 reg clk=0, rst_n=0;
 always #50 clk=~clk;
 localparam CS=23, SCLK=21, MOSI=19;  // chip_top SPI pad positions
 reg [37:0] pins=38'b0;
 wire miso, miso_oe;
 wire [3:0] analog;
 chip_core dut(.clk(clk),.rst_n(rst_n),.spi_cs_n(pins[CS]),.spi_sclk(pins[SCLK]),
   .spi_mosi(pins[MOSI]),.spi_miso(miso),.spi_miso_oe(miso_oe),.analog(analog));
 reg [31:0] result;
 integer n;
 reg [11:0] parameters_seen;
 integer selected_voice, selected_set;
 reg [11:0] last_tick_amp, last_tick_filter; // voice 0 levels at the previous tick
 time last_tick_time, set_write_time;
 always @(posedge clk) begin
   if(dut.i_control.write_valid && dut.i_control.address==16'h0210) set_write_time<=$time;
   if(dut.i_control.parameter_index==0) begin
     last_tick_amp<=dut.envelope[11:0]; last_tick_filter<=dut.i_control.filter_envelope[11:0];
     last_tick_time<=$time;
   end
 end
 // Return on a tick clock: all twelve envelopes reflect the previous tick.
 task wait_tick;
   do @(negedge clk); while(dut.i_control.parameter_index!==0);
 endtask
 reg manual_feedback=0;reg [5:0] feedback=0;integer feedback_count[0:5];
 always @(negedge clk)if(manual_feedback)begin
  for(integer v=0;v<6;v=v+1)begin
   if(feedback_count[v]==49+10*v)begin feedback[v]=!feedback[v];feedback_count[v]=0;end
   else feedback_count[v]=feedback_count[v]+1;
  end
 end
 task transfer(input [63:0] frame, input integer bits);
   begin
     pins[CS]=0; repeat(8) @(negedge clk);
     result=0;
     for(integer k=0;k<bits;k=k+1) begin
       pins[MOSI]=k<64 ? frame[63-k] : 0;
       repeat(8) @(negedge clk);
       pins[SCLK]=1;
       if(k>=32 && k<64) result={result[30:0],miso};
       repeat(8) @(negedge clk); pins[SCLK]=0;
     end
     repeat(8) @(negedge clk); pins[CS]=1;
     repeat(8) @(negedge clk);
     if(miso_oe!==0) $fatal(1,"MISO must release with CS high");
   end
 endtask
 // 10 MHz SCLK on its own time base (no relation to clk's phase): header,
 // then `words` 32-bit words (plus `extra` stray bits); rx collects MISO.
 reg [31:0] tx_words[0:15], rx_words[0:15];
 task fast(input [7:0] command, input [15:0] a, input integer words, input integer extra);
   reg [31:0] header, w;
   begin
     header={command,a[7:0],a[15:8],8'h00};
     #13 pins[CS]=0; #37;
     for(integer k=0;k<32*(words+1)+extra;k=k+1) begin
       w = k<32 ? header : tx_words[(k-32)/32];
       pins[MOSI]=w[31-k%32]; #50 pins[SCLK]=1;
       if(k>=32) rx_words[(k-32)/32][31-k%32]=miso;
       #50 pins[SCLK]=0;
     end
     #50 pins[CS]=1; #500;
   end
 endtask
 task wr(input [7:0] a,input [31:0] d);
   transfer({8'h02,a,16'b0,d},64);
 endtask
 task rd(input [7:0] a,input [31:0] expected);
   begin
     transfer({8'h01,a,48'b0},64);
     if(result!==expected) $fatal(1,"read %h: got %h expected %h",a,result,expected);
   end
 endtask
 // Page 1: per-voice filter envelope bank.
 task wr1(input [7:0] a,input [31:0] d);
   transfer({8'h02,a,8'h01,8'h00,d},64);
 endtask
 task rd1(input [7:0] a,input [31:0] expected);
   begin
     transfer({8'h01,a,8'h01,8'h00,32'b0},64);
     if(result!==expected) $fatal(1,"read page 1 %h: got %h expected %h",a,result,expected);
   end
 endtask
 // Page 2: shared envelope sets A (0x200) and B (0x208), set B mask (0x210).
 task wr2(input [7:0] a,input [31:0] d);
   transfer({8'h02,a,8'h02,8'h00,d},64);
 endtask
 task rd2(input [7:0] a,input [31:0] expected);
   begin
     transfer({8'h01,a,8'h02,8'h00,32'b0},64);
     if(result!==expected) $fatal(1,"read page 2 %h: got %h expected %h",a,result,expected);
   end
 endtask
 task commit;
   transfer(64'h0300000000000000,64);
 endtask
 initial begin
   pins[CS]=1;
   repeat(5) @(negedge clk); rst_n=1; repeat(10) @(negedge clk);
   rd(240,32'h57530500); rd(241,1); rd(242,0);rd(243,63);
   // The legacy compatibility pitch registers (0-5, 32-37) are unmapped.
   wr(0,1000); rd(0,0); rd(32,0);
   for(n=0;n<6;n=n+1) wr(8+n,2000+n);
   wr(16,63); wr(17,3000);
   if(dut.gate!==0 || dut.mix_vol!==0) $fatal(1,"staged writes leaked to analog");
   rd(8,2000); rd(40,0); commit(); rd(242,1); rd(32,0); repeat(8) @(negedge clk);
   for(n=0;n<6;n=n+1) begin
     if(dut.vcf_cv[n]!==2000+n)
       $fatal(1,"voice %0d commit failed",n);
   end
   if(dut.gate!==63 || dut.mix_vol!==3000) $fatal(1,"gate/volume commit failed");
   // Timbre fields are live; pitch and measurement still stage. The old
   // per-voice envelope offsets 0-3 are unmapped in both windows.
   for(n=0;n<6;n=n+1) begin
     wr(64+n*8,32'hff123456); wr(65+n*8,200+n);
     wr(66+n*8,2048+n); wr(67+n*8,300+n);
     wr(68+n*8,n); wr(69+n*8,100+n); wr(70+n*8,32'hffffffff);
     rd(64+n*8,0); rd(65+n*8,0); rd(66+n*8,0); rd(67+n*8,0);
     rd(128+n*8,0); rd(129+n*8,0); rd(130+n*8,0); rd(131+n*8,0);
     rd(134+n*8,0);
     rd(70+n*8,65535);
   end
   for(n=0;n<16;n=n+1) rd2(n,32'(n%4==0 ? 33546:n%4==1 ? 1677:n%4==2 ? 3071:16773));
   for(n=0;n<6;n=n+1) begin
     rd(132+n*8,n); rd(133+n*8,100+n);
     if(dut.resonance[n*12+:12]!==100+n || dut.waveform[n*2+:2]!==2'(n) ||
        dut.filter_mode[n*2+:2]!==2'(n>>2)) $fatal(1,"timbre writes must be live");
   end
   commit();
   for(n=0;n<6;n=n+1) begin
     rd(128+n*8,0);rd(132+n*8,n);rd(133+n*8,100+n);
     if(dut.resonance[n*12+:12]!==100+n || dut.waveform[n*2+:2]!==2'(n) || dut.filter_mode[n*2+:2]!==2'(n>>2))
       $fatal(1,"extended output commit failed");
   end
   // The damping DAC code is resonance scaled by the (here unmodulated) cutoff.
   repeat(8) @(negedge clk);
   for(n=0;n<6;n=n+1)
     if(dut.damping[n*12+:12]!==12'((24'(100+n)*24'(2000+n))>>12) || dut.i_analog.damping!==dut.damping)
       $fatal(1,"voice %0d damping %0d",n,dut.damping[n*12+:12]);
   // Filter amount stays per voice in both page-1 windows; the old
   // per-voice filter envelope offsets 0-3 are unmapped.
   for(n=0;n<6;n=n+1) begin
     wr1(n*8,32'hff000100+n); wr1(2+n*8,32'hfffff800+n);
     wr1(4+n*8,32'hfffff000+n); wr1(5+n*8,7);
     rd1(n*8,0); rd1(2+n*8,0); rd1(4+n*8,32'h1000+n); rd1(5+n*8,0);
     rd1(128+n*8,0); rd1(132+n*8,32'h1000+n);
   end
   // Page 2 sets: live masked writes read back at the same address.
   for(n=0;n<2;n=n+1) begin
     wr2(n*8,32'hff123400+n); wr2(1+n*8,200+n); wr2(2+n*8,32'hfffff800+n); wr2(3+n*8,300+n);
     wr2(4+n*8,256+n); wr2(5+n*8,210+n); wr2(6+n*8,32'hfffff400+n); wr2(7+n*8,310+n);
     rd2(n*8,32'h123400+n); rd2(1+n*8,200+n); rd2(2+n*8,32'h800+n); rd2(3+n*8,300+n);
     rd2(4+n*8,256+n); rd2(5+n*8,210+n); rd2(6+n*8,32'h400+n); rd2(7+n*8,310+n);
   end
   wr2(16,32'hffffffea); rd2(16,32'h2a); // voices 1, 3, 5 on set B
   wr2(17,5); rd2(17,0); rd2(128,0);
   // Page 3 is unmapped: its writes do not alias page 2.
   transfer({8'h02,8'h00,8'h03,8'h00,32'd5},64); rd2(0,32'h123400);
   commit();
   rd2(0,32'h123400); rd2(16,32'h2a);
   for(n=0;n<6;n=n+1) rd1(132+n*8,32'h1000+n);
   // One parameter bus must deliver each envelope its voice's set, amp or filter.
   parameters_seen=0;
   repeat(120) begin
     @(negedge clk);
     if(dut.i_control.parameter_index>=12) $fatal(1,"invalid envelope request");
     selected_voice=dut.i_control.parameter_index;
     parameters_seen[selected_voice]=1;
     if(selected_voice>=6) selected_voice=selected_voice-6;
     selected_set=(32'h2a>>selected_voice)&1;
     if(dut.i_control.parameter_index<6 ?
        (dut.i_control.attack_rate!==24'(32'h123400+selected_set) ||
         dut.i_control.decay_rate!==24'(200+selected_set) ||
         dut.i_control.sustain!==12'(32'h800+selected_set) ||
         dut.i_control.release_rate!==24'(300+selected_set)) :
        (dut.i_control.attack_rate!==24'(256+selected_set) ||
         dut.i_control.decay_rate!==24'(210+selected_set) ||
         dut.i_control.sustain!==12'(32'h400+selected_set) ||
         dut.i_control.release_rate!==24'(310+selected_set)))
       $fatal(1,"envelope %0d got the wrong set or bank",dut.i_control.parameter_index);
   end
   if(parameters_seen!==12'hfff) $fatal(1,"envelope engine did not request all twelve slots");
   // Voices on A and B run different rates at once; a voice moved to B mid-note
   // takes B's rate on the next tick. A: amp 16, filter 32 per tick; B: 4x.
   for(n=0;n<6;n=n+1) wr1(4+n*8,0);
   for(n=0;n<2;n=n+1) begin
     wr2(n*8,32'h10000<<(2*n)); wr2(1+n*8,0); wr2(2+n*8,4095); wr2(3+n*8,0);
     wr2(4+n*8,32'h20000<<(2*n)); wr2(5+n*8,0); wr2(6+n*8,4095); wr2(7+n*8,0);
   end
   wr(16,0); commit(); repeat(250) @(negedge clk);
   if(dut.envelope!==0) $fatal(1,"zero release");
   wr2(16,2); wr(16,3); commit();
   do wait_tick(); while(dut.envelope[11:0]===0);
   if(dut.envelope[11:0]===0 || dut.envelope[23:12]!==4*dut.envelope[11:0] ||
      dut.i_control.filter_envelope[11:0]!==2*dut.envelope[11:0] ||
      dut.i_control.filter_envelope[23:12]!==8*dut.envelope[11:0])
     $fatal(1,"set A/B rates amp %0d %0d filter %0d %0d",dut.envelope[11:0],dut.envelope[23:12],
       dut.i_control.filter_envelope[11:0],dut.i_control.filter_envelope[23:12]);
   if(dut.envelope[11:0]-last_tick_amp!==16) $fatal(1,"voice 0 not on set A rate");
   wr2(16,3);
   // The first tick whose processing started after the mask write.
   wait_tick(); if(last_tick_time<=set_write_time) wait_tick();
   if(dut.envelope[11:0]-last_tick_amp!==64 || dut.i_control.filter_envelope[11:0]-last_tick_filter!==128)
     $fatal(1,"reassignment missed the next tick: amp +%0d filter +%0d",
       dut.envelope[11:0]-last_tick_amp,dut.i_control.filter_envelope[11:0]-last_tick_filter);
   wr(16,0); commit(); repeat(250) @(negedge clk);
   if(dut.envelope!==0 || dut.i_control.filter_envelope!==0) $fatal(1,"set release");
   // Immediate envelopes: cutoff = base + amount*level/4096, clamped.
   // Voices 0-1 use set A's filter sustain, 2-3 set B's.
   for(n=0;n<2;n=n+1) begin
     wr2(n*8,0); wr2(1+n*8,0); wr2(2+n*8,1000); wr2(3+n*8,0);
     wr2(4+n*8,0); wr2(5+n*8,0); wr2(7+n*8,0);
   end
   wr2(6,2048); wr2(14,4095); wr2(16,12);
   wr1(4,2048);           wr(8,1000);  // +1024
   wr1(12,32'hfffff800);  wr(9,3000);  // -1024
   wr1(20,4095);          wr(10,4000); // clamps high
   wr1(28,32'hfffff000);  wr(11,100);  // clamps low
   wr(16,0); commit(); repeat(250) @(negedge clk);
   if(dut.vcf_cv[0]!==1000 || dut.vcf_cv[1]!==3000 || dut.vcf_cv[2]!==4000 || dut.vcf_cv[3]!==100)
     $fatal(1,"filter envelope moved cutoff with gates off");
   wr(16,15); commit(); repeat(250) @(negedge clk);
   if(dut.vcf_cv[0]!==2024 || dut.vcf_cv[1]!==1976 || dut.vcf_cv[2]!==4095 || dut.vcf_cv[3]!==0)
     $fatal(1,"filter envelope modulation %0d %0d %0d %0d",dut.vcf_cv[0],dut.vcf_cv[1],dut.vcf_cv[2],dut.vcf_cv[3]);
   if(dut.i_control.filter_envelope[11:0]!==2048 || dut.envelope[11:0]===2048)
     $fatal(1,"filter and amp envelopes not independent");
   wr(16,0); commit(); repeat(250) @(negedge clk);
   if(dut.vcf_cv[0]!==1000 || dut.vcf_cv[3]!==100) $fatal(1,"filter envelope release");
   for(n=0;n<6;n=n+1) wr1(4+n*8,0);
   wr(8,2000); commit();
   // Aborted, oversized, reserved-field and unknown commands cannot alter state.
   transfer({8'h02,8'h08,16'b0,32'd99},63); rd(8,2000);
   transfer({8'h02,8'h08,16'b0,32'd99},65); rd(8,99); wr(8,2000);
   transfer({8'h02,8'h08,16'h0001,32'd99},64); rd(8,2000);
   transfer({8'h05,8'h08,16'b0,32'd99},64); rd(8,2000);
   rd(242,10);
   wr(8,32'hfffffabc); rd(8,32'habc); rd(40,2000);
   transfer(64'h0300000000000001,64); rd(40,2000);
   transfer(64'h0300010000000000,64); rd(40,2000);
   commit(); rd(40,32'habc); rd(242,11);
   wr(16,0); commit(); if(dut.gate!==0) $fatal(1,"note-off commit");
   // 10 MHz SCLK: single read, burst write+commit, burst readback, pages.
   fast(1,240,1,0); if(rx_words[0]!==32'h57530500) $fatal(1,"fast read id %h",rx_words[0]);
   for(n=0;n<6;n=n+1) tx_words[n]=32'hfff00000|(3000+n);
   rd(242,12); fast(4,8,6,0); rd(242,13);
   repeat(8) @(negedge clk);
   for(n=0;n<6;n=n+1) if(dut.vcf_cv[n]!==3000+n) $fatal(1,"burst write commit voice %0d",n);
   fast(1,40,6,0);
   for(n=0;n<6;n=n+1) if(rx_words[n]!==3000+n) $fatal(1,"burst read %0d got %h",n,rx_words[n]);
   for(n=0;n<5;n=n+1) tx_words[n]=100+n;
   fast(2,16'h0200,5,0); fast(1,16'h0200,5,0);
   for(n=0;n<5;n=n+1) if(rx_words[n]!==100+n) $fatal(1,"page 2 burst %0d got %h",n,rx_words[n]);
   // Complete envelope words stay live even when a burst cannot commit.
   tx_words[0]=777; tx_words[1]=888;
   fast(4,16'h0200,1,5); rd(242,13); rd2(0,777); rd2(1,101);
   transfer({8'h02,8'h00,8'h02,8'h00,32'd999},63); rd2(0,777);
   transfer({8'h02,8'h80,8'h02,8'h00,32'd999},64); rd2(0,777); rd2(128,0);
   transfer({8'h02,8'h00,8'h02,8'h01,32'd999},64); rd2(0,777);
   // WRITE_COMMIT ending mid-word stages complete words but does not commit.
   tx_words[0]=1111; tx_words[1]=2222; fast(4,8,1,5); rd(242,13); rd(8,1111); rd(40,3000);
   // Plain COMMIT at 10 MHz.
   tx_words[0]=0; fast(3,0,1,0); rd(242,14); rd(40,1111);
   for(n=0;n<8;n=n+1) wr2(n,n%4==2 ? 3071:(n%4==0 ? 33546:n%4==1 ? 1677:16773));
   wr2(16,0); wr(8,2000); commit();
   // Real SPI parameters drive the connected ADSR and macro input.
   wr2(0,0);wr2(1,0);wr2(2,1234);wr2(3,0);wr(16,1);commit();
   repeat(350) @(negedge clk);
   if(dut.envelope[11:0]!==1234 || dut.i_analog.envelope!==dut.envelope)
     $fatal(1,"SPI ADSR did not reach analog boundary");
   wr2(2,2345); rd2(2,2345);
   repeat(250) @(negedge clk);
   if(dut.envelope[11:0]!==2345) $fatal(1,"live sustain needs no commit");
   wr(16,0);commit();repeat(250) @(negedge clk);
   if(dut.envelope[11:0]!==0) $fatal(1,"SPI ADSR release failed");
   // End-to-end fresh SPI measurement and direct DAC codes for all six voices.
   // Feedback injection tests the digital interface, not physical VCO fidelity.
   for(n=0;n<6;n=n+1)begin feedback_count[n]=0;wr(70+8*n,16'h8000 | (n<<12) | (2768+n));wr(71+8*n,3);end
   if(dut.pitch_fine[11:0]!==4095)$fatal(1,"raw staging leaked");
   commit();
   force dut.osc_feedback=feedback;
   manual_feedback=1;
   // One shared counter measures the six voices in turn: settle plus 32
   // periods each.
   repeat(110000)@(negedge clk);
   for(n=0;n<6;n=n+1)begin
    if(dut.pitch_fine[n*12+:12]!==12'(2768+n) || dut.pitch_octave[n*3+:3]!==3'(n))
      $fatal(1,"raw pitch did not reach analog boundary");
    rd(134+8*n,16'h8000 | (n<<12) | (2768+n));rd(135+8*n,3);
    transfer({8'h01,8'(176+n),48'b0},64);
    if(result[31:28]!==4'b1001 || result[23:0]!==24'(32*(100+20*n)))
      $fatal(1,"SPI voice %0d measurement %h",n,result);
   end
   // Pitch change invalidates held ticks, while other voices retain results.
   wr(70,16'hbad1);commit();
   transfer({8'h01,8'hb0,48'b0},64);
   if(result[31] || !result[29])$fatal(1,"old pitch measurement reused");
   transfer({8'h01,8'hb1,48'b0},64);
   if(!result[31])$fatal(1,"voice isolation failed");
   repeat(20000)@(negedge clk);
   // Toggle request even at the same pitch and read a fresh held result.
   wr(71,1);commit();
   transfer({8'h01,8'hb0,48'b0},64);
   if(result[31] || result[28])$fatal(1,"new request not invalidated/tagged");
   repeat(20000)@(negedge clk);
   transfer({8'h01,8'hb0,48'b0},64);
   if(result[31:28]!==4'b1000 || result[23:0]!==3200)$fatal(1,"fresh measurement failed");
   manual_feedback=0;release dut.osc_feedback;
   // Reset discards staging, mutes voices and resets commit generation.
   pins[CS]=0; rst_n=0; repeat(6) @(negedge clk);
   if(miso_oe!==0) $fatal(1,"reset must release MISO");
   pins[CS]=1; rst_n=1; repeat(10) @(negedge clk);
   rd(8,0); rd(40,0); rd(242,0);rd2(0,33546);rd2(2,3071);rd2(12,33546);rd2(15,16773);rd2(16,0);
   rd(133,0);rd1(132,0);
   $display("PASS: SPI staged/active readback, atomic commit, shared envelope sets, filter envelope, malformed frames and reset");
   $finish;
 end
 initial begin #80000000; $fatal(1,"SPI timeout"); end
endmodule
