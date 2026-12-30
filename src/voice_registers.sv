// Live envelope/timbre controls; pitch, measurement, cutoff, gate and volume stage.
// Capability bits 3/4 advertise live envelope/timbre writes respectively;
// bit 5 advertises the shared page-2 envelope sets.
`default_nettype none
module voice_registers #(parameter [31:0] CAPABILITIES=7)(input wire clk, rst,
 input wire write_valid, commit_valid, input wire [15:0] address,
 input wire [31:0] write_data, output reg [31:0] read_data,
 output reg [89:0] active_state,
 input wire [3:0] parameter_index,
 output reg [23:0] attack_rate,decay_rate,release_rate,
 output reg [11:0] sustain,
 output wire [71:0] resonance, output wire [11:0] waveform,filter_mode,
 output wire [95:0] pitch_override,output wire [11:0] measurement_control,
 output wire [77:0] filter_amount,
 input wire [191:0] measurement_status);
 wire [7:0] index=address[7:0];
 wire page0=address[15:8]==0, page1=address[15:8]==1, page2=address[15:8]==2;
 // Per-voice extended offsets 4-7 at voice*4+offset-4; offsets 0-3 are unmapped.
 // Both read windows alias the same storage for live timbre fields.
 wire [31:0] extended_staged[0:23];
 reg [31:0] extended_active[0:23];
 reg [12:0] amount[0:5];
 function automatic [31:0] masked(input [2:0] field,input [31:0] data);
   case(field)
     4: masked={28'b0,data[3:0]};
     5: masked={20'b0,data[11:0]};
     6: masked={16'b0,data[15:0]};
     7: masked={30'b0,data[1:0]};
     default: masked=0;
   endcase
 endfunction
 for(genvar v=0;v<6;v=v+1) begin: extended_outputs
   assign waveform[v*2+:2]=extended_active[v*4][1:0];
   assign filter_mode[v*2+:2]=extended_active[v*4][3:2];
   assign resonance[v*12+:12]=extended_active[v*4+1][11:0];
   assign pitch_override[v*16+:16]=extended_active[v*4+2][15:0];
   assign measurement_control[v*2+:2]=extended_active[v*4+3][1:0];
   assign filter_amount[v*13+:13]=amount[v];
   always @(posedge clk) begin
     if(rst) amount[v]<=0;
     else if(write_valid && page1 && index==8'(8*v+4)) amount[v]<=write_data[12:0];
   end
 end
 // Two shared envelope sets (A, B) at page 2 index 8*s: amp attack, decay,
 // sustain, release at offsets 0-3 and the filter envelope at 4-7.
 // Bit v of set_b puts voice v's amp and filter envelopes on set B.
 reg [23:0] envelope_set[0:15];
 reg [5:0] set_b;
 function automatic [23:0] envelope_default(input integer field);
   case(field)
     0: envelope_default=33546;
     1: envelope_default=1677;
     2: envelope_default=3071;
     3: envelope_default=16773;
     default: envelope_default=0;
   endcase
 endfunction
 for(genvar i=0;i<16;i=i+1) begin: envelope_storage
   always @(posedge clk) begin
     if(rst) envelope_set[i]<=envelope_default(i%4);
     else if(write_valid && page2 && index==8'(i))
       envelope_set[i]<=i%4==2 ? {12'b0,write_data[11:0]} : write_data[23:0];
   end
 end
 always @(posedge clk) begin
   if(rst) set_b<=0;
   else if(write_valid && page2 && index==16) set_b<=write_data[5:0];
 end
 // Envelope i (amp 0-5, filter 6-11) reads its voice's set: a 4-way select.
 reg [3:0] envelope_base;
 always @* begin
   envelope_base=0;
   for(integer v=0;v<6;v=v+1) begin
     if(parameter_index==4'(v)) envelope_base={set_b[v],3'd0};
     if(parameter_index==4'(v+6)) envelope_base={set_b[v],3'd4};
   end
   attack_rate=envelope_set[envelope_base];
   decay_rate=envelope_set[envelope_base+1];
   sustain=envelope_set[envelope_base+2][11:0];
   release_rate=envelope_set[envelope_base+3];
 end
 // Static address decoding lets synthesis prune unused upper/reserved bits.
 for(genvar i=0;i<24;i=i+1) begin: extended_storage
   localparam [7:0] ADDRESS=8'(64+8*(i/4)+4+i%4);
   if(i%4<2) begin: live_control
     assign extended_staged[i]=extended_active[i];
     always @(posedge clk) begin
       if(rst) extended_active[i]<=0;
       else if(write_valid && page0 && index==ADDRESS)
         extended_active[i]<=masked(3'(4+i%4),write_data);
     end
   end else begin: staged_control
     reg [31:0] value;
     assign extended_staged[i]=value;
     always @(posedge clk) begin
       if(rst) begin value<=0;extended_active[i]<=0;end
       else begin
         if(write_valid && page0 && index==ADDRESS) value<=masked(3'(4+i%4),write_data);
         if(commit_valid) extended_active[i]<=value;
       end
     end
   end
 end
 reg [89:0] staged;
 reg [31:0] generation;
 // Layout: six cutoff words, gate[5:0], volume[11:0]. Pitch is raw only
 // (extended field 6).
 always @(posedge clk) begin
   if (rst) begin
     staged <= 0; active_state <= 0; generation <= 0;
   end else begin
     if (write_valid && page0) begin
       if (index >= 8 && index < 14) staged[(index-8)*12 +: 12] <= write_data[11:0];
       else if (index == 16) staged[72 +: 6] <= write_data[5:0];
       else if (index == 17) staged[78 +: 12] <= write_data[11:0];
     end
     if (commit_valid) begin
       active_state <= staged; generation <= generation+1;
     end
   end
 end
 wire extended_window=(index>=64 && index<112) || (index>=128 && index<176);
 wire [4:0] extended_slot={index[5:3],index[1:0]};
 always @* begin
   read_data = 0;
   if (page2) begin
     if (index < 16) read_data = {8'b0,envelope_set[index[3:0]]};
     else if (index == 16) read_data = {26'b0,set_b};
   end else if (page1) begin
     if ((index<48 || (index>=128 && index<176)) && index[2:0]==4)
       read_data = {19'b0,amount[index[5:3]]};
   end else if (page0) begin
     if (extended_window) begin
       if (index[2]) read_data = index[7] || !index[1] ?
         extended_active[extended_slot] : extended_staged[extended_slot];
     end
     else if(index>=176 && index<182) read_data=measurement_status[(index-176)*32+:32];
     else if (index >= 8 && index < 14) read_data = {20'b0,staged[(index-8)*12 +: 12]};
     else if (index == 16) read_data = {26'b0,staged[72 +: 6]};
     else if (index == 17) read_data = {20'b0,staged[78 +: 12]};
     else if (index >= 40 && index < 46) read_data = {20'b0,active_state[(index-40)*12 +: 12]};
     else if (index == 48) read_data = {26'b0,active_state[72 +: 6]};
     else if (index == 49) read_data = {20'b0,active_state[78 +: 12]};
     else if (index == 240) read_data = 32'h57530500; // WS protocol identifier
     else if (index == 241) read_data = 1; // controller: SPI host
     else if (index == 242) read_data = generation;
     else if (index == 243) read_data = CAPABILITIES | 32'h38;
   end
 end
endmodule
`default_nettype wire
