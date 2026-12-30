// Linear-current ADSR envelopes; rates are Q12 codes per 10 us tick.
// One shared datapath visits envelope i on the ith clock after each tick;
// gate edges still change every envelope's stage on the clock they arrive.
`default_nettype none
module voice_adsr #(parameter integer CLOCK_HZ=10000000, parameter integer VOICES=6)(
 input wire clk,rst, input wire [VOICES-1:0] gate,
 output wire [((VOICES>1)?$clog2(VOICES):1)-1:0] parameter_index,
 input wire [23:0] attack_rate,decay_rate,release_rate,
 input wire [11:0] sustain, output wire [VOICES*12-1:0] levels);
 localparam integer TICK_CYCLES=CLOCK_HZ/100000;
 localparam integer CW=(TICK_CYCLES>1)?$clog2(TICK_CYCLES):1;
 localparam integer IW=(VOICES>1)?$clog2(VOICES):1;
 localparam [23:0] FULL=24'hfff000;
 localparam [2:0] IDLE=0,ATTACK=1,DECAY=2,SUSTAIN=3,RELEASE=4;
 reg [CW-1:0] divider;
 wire tick=divider==CW'(TICK_CYCLES-1);
 reg [VOICES-1:0] previous_gate;
 wire [VOICES-1:0] edge_seen=gate^previous_gate;
 reg [23:0] level[0:VOICES-1];
 reg [2:0] state[0:VOICES-1];
 reg busy;
 reg [IW-1:0] next_slot;
 // Envelope 0 on the tick clock itself, then 1..VOICES-1 on following clocks.
 wire active=tick || busy;
 wire [IW-1:0] slot=tick ? IW'(0):next_slot;
 // The register bank returns this envelope's parameters combinationally.
 assign parameter_index=slot;
 wire [23:0] a=attack_rate, d=decay_rate, r=release_rate;
 wire [23:0] s={sustain,12'b0}, l=level[slot];
 always @(posedge clk) begin
   if(rst) begin
     divider<=0; previous_gate<=0; busy<=0; next_slot<=0;
     for(integer i=0;i<VOICES;i=i+1) begin level[i]<=0;state[i]<=IDLE;end
   end else begin
     divider<=tick ? CW'(0):divider+1'b1;
     previous_gate<=gate;
     if(active) begin
       busy<=slot!=IW'(VOICES-1);
       if(slot!=IW'(VOICES-1)) next_slot<=slot+1'b1;
     end
     // Gate edges have priority; retrigger preserves the current level.
     for(integer i=0;i<VOICES;i=i+1)
       if(gate[i] && !previous_gate[i]) state[i]<=ATTACK;
       else if(!gate[i] && previous_gate[i]) state[i]<=RELEASE;
     if(active && !edge_seen[slot])
       case(state[slot])
         ATTACK: if(a==0 || a>=FULL-l) begin level[slot]<=FULL;state[slot]<=DECAY; end
                 else level[slot]<=l+a;
         DECAY: if(l<=s || d==0 || d>=l-s) begin level[slot]<=s;state[slot]<=SUSTAIN; end
                else level[slot]<=l-d;
         SUSTAIN: level[slot]<=s;
         RELEASE: if(r==0 || r>=l) begin level[slot]<=0;state[slot]<=IDLE; end
                  else level[slot]<=l-r;
         default: begin level[slot]<=0;state[slot]<=IDLE;end
       endcase
   end
 end
 for(genvar i=0;i<VOICES;i=i+1) begin: unpack_levels
   assign levels[i*12+:12]=level[i][23:12];
 end
`ifndef SYNTHESIS
 initial if(CLOCK_HZ<100000 || CLOCK_HZ%100000!=0)
   $fatal(1,"ADSR clock must be a multiple of 100 kHz");
 initial if(VOICES>TICK_CYCLES)
   $fatal(1,"ADSR engine needs at least one clock per envelope per tick");
`endif
endmodule
`default_nettype wire
