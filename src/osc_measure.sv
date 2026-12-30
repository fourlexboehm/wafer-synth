// Clock-domain-safe oscillator period measurement, no ADC or tuning algorithm.
// One period counter serves every voice in turn: requests queue and the
// lowest-numbered pending voice is measured next, so requesting several
// voices at once takes proportionally longer. Each voice keeps its own result
// and status word.
`default_nettype none
module osc_measure #(
 parameter integer VOICES=6, COUNTER_BITS=24, PERIODS=32, SETTLE_CYCLES=10000
)(input wire clk,rst,
 input wire [VOICES-1:0] enable,request_phase,restart,osc_async,
 output wire [VOICES*32-1:0] status);
 localparam integer PERIOD_BITS=$clog2(PERIODS+1);
 localparam integer SETTLE_BITS=(SETTLE_CYCLES<1) ? 1:$clog2(SETTLE_CYCLES+1);
 localparam integer SELECT_BITS=(VOICES<2) ? 1:$clog2(VOICES);
 // Per-voice request and result.
 reg [VOICES-1:0] enabled_before,phase_before,valid,timeout;
 reg [COUNTER_BITS-1:0] measured[VOICES];
 reg [3:0] sequence_number[VOICES];
 // A request is open from a stable enable until it completes or times out.
 wire [VOICES-1:0] cleared=~enable | ~enabled_before | (phase_before^request_phase) | restart;
 wire [VOICES-1:0] pending=~cleared & ~valid & ~timeout;
 // Shared engine.
 reg busy,armed,previous;
 reg [SELECT_BITS-1:0] active;
 (* async_reg="true" *) reg [1:0] sync;
 reg [COUNTER_BITS-1:0] ticks;
 reg [PERIOD_BITS-1:0] periods;
 reg [SETTLE_BITS-1:0] settle;
 wire rising=sync[1] && !previous;
 wire [COUNTER_BITS-1:0] elapsed=ticks+1'b1;
 reg [SELECT_BITS-1:0] next;
 always @* begin
  next=0;
  for(integer v=VOICES-1;v>=0;v=v-1)if(pending[v])next=SELECT_BITS'(v);
 end
 for(genvar v=0;v<VOICES;v=v+1)begin: voices
  assign status[v*32+:32]={valid[v],timeout[v],(enable[v] && !valid[v] && !timeout[v]),phase_before[v],
                           sequence_number[v],24'(measured[v])};
 end
 always @(posedge clk)begin
  if(rst)begin
   enabled_before<=0;phase_before<=0;valid<=0;timeout<=0;
   for(integer v=0;v<VOICES;v=v+1)begin measured[v]<=0;sequence_number[v]<=0;end
   busy<=0;armed<=0;previous<=0;active<=0;sync<=0;ticks<=0;periods<=0;settle<=0;
  end else begin
   enabled_before<=enable;phase_before<=request_phase;
   sync<={sync[0],osc_async[active]};previous<=sync[1];
   for(integer v=0;v<VOICES;v=v+1)if(cleared[v])begin valid[v]<=0;timeout[v]<=0;measured[v]<=0;end
   if(busy && cleared[active])busy<=0;
   else if(!busy)begin
    // Wait out the settle time on the newly selected oscillator; it also
    // flushes the synchronizer and edge detector of the previous voice.
    if(|pending)begin busy<=1;active<=next;armed<=0;ticks<=0;periods<=0;settle<=SETTLE_BITS'(SETTLE_CYCLES);end
   end else if(settle!=0)begin settle<=settle-1'b1;ticks<=0;end
   else if(&ticks)begin timeout[active]<=1;busy<=0;end
   else begin
    ticks<=ticks+1'b1;
    if(rising)begin
     if(!armed)begin armed<=1;ticks<=0;periods<=0;end
     else if(periods==PERIOD_BITS'(PERIODS-1))begin
      measured[active]<=elapsed;valid[active]<=1;busy<=0;
      sequence_number[active]<=sequence_number[active]+1'b1;
     end else periods<=periods+1'b1;
    end
   end
  end
 end
endmodule
`default_nettype wire
