// SPI mode 0, MSB-first, SCLK <= clk. One CS assertion carries a 32-bit
// header, command[7:0] index[7:0] page[7:0] reserved[7:0]=0, then any number
// of 32-bit data words at consecutive addresses {page,index}+k:
//   READ=1    returns each register during its data word (snapshot per word)
//   WRITE=2   stages each word as it completes
//   COMMIT=3  exactly one zero word with address 0; commits when CS rises
//   WRITE_COMMIT=4  WRITE, then commits when CS rises on a word boundary
// A trailing partial word is discarded; a WRITE_COMMIT ending mid-word does
// not commit. A 64-clock frame is the original single-register protocol.
// The shift logic runs on SCLK. Writes cross to clk through a toggle
// handshake (32 SCLK periods per word). Reads need the address eight SCLK
// periods before the data, so SCLK must not exceed clk. CS must stay high
// for >= 4 clk between frames so the commit edge is seen.
`default_nettype none
module spi_control(input wire clk, rst, cs_n, sclk, mosi,
 output wire miso, output wire miso_oe,
 output reg write_valid, commit_valid, output reg [15:0] address,
 output reg [31:0] write_data, input wire [31:0] read_data);
 localparam [7:0] READ=1, WRITE=2, COMMIT=3, WRITE_COMMIT=4;
 // ---------------- SCLK domain ----------------
 // rst (clk domain) also resets the SCLK domain asynchronously: it has no
 // clock of its own while SCLK is idle.
 /* verilator lint_off SYNCASYNCNET */
 wire frame_rst = cs_n || rst;
 reg [5:0] bits;            // bits in the current header/word, 0..31
 reg in_data;               // header complete
 reg [30:0] shift;          // received bits of the current header/word
 reg [7:0] command;
 reg [15:0] base;
 reg [15:0] words;          // completed data words
 reg header_ok;
 // Stable between frames: SCLK-domain outputs read by clk after CS rises.
 reg armed;                 // a commit is due when CS rises
 reg wr_toggle, hdr_toggle, rd_toggle;
 reg [15:0] wr_address;
 reg [31:0] wr_data;
 wire [31:0] word = {shift, mosi};
 always @(posedge sclk or posedge frame_rst) begin
   if (frame_rst) begin
     bits <= 0; in_data <= 0; words <= 0;
   end else begin
     bits <= bits == 31 ? 6'd0 : bits + 1'b1;
     if (bits == 31) begin
       in_data <= 1;
       if (in_data) words <= words + 1'b1;
     end
   end
 end
 always @(posedge sclk or posedge rst) begin
   if (rst) begin
     shift <= 0; command <= 0; base <= 0; header_ok <= 0; armed <= 0;
     wr_toggle <= 0; hdr_toggle <= 0; wr_address <= 0; wr_data <= 0;
   end else begin
     shift <= {shift[29:0], mosi};
     // The first edge of each frame clears the previous frame's commit.
     armed <= 0;
     if (!in_data && bits == 23) begin
       // Index and page are known: start the read fetch early.
       base <= {shift[6:0], mosi, shift[14:7]};
       hdr_toggle <= !hdr_toggle;
     end
     if (bits == 31) begin
       if (!in_data) begin
         command <= word[31:24];
         header_ok <= word[7:0] == 0 && word[31:24] >= READ && word[31:24] <= WRITE_COMMIT;
       end else if (header_ok) begin
         if (command == WRITE || command == WRITE_COMMIT) begin
           wr_address <= base + words; wr_data <= word; wr_toggle <= !wr_toggle;
           armed <= command == WRITE_COMMIT;
         end
         if (command == COMMIT)
           armed <= words == 0 && base == 0 && word == 0;
       end
     end
   end
 end
 // MISO: load the fetched word as its first bit is due, then shift out.
 reg [31:0] miso_shift;
 reg [31:0] read_hold;      // clk domain, stable when loaded here
 always @(negedge sclk or posedge frame_rst) begin
   if (frame_rst) begin
     miso_shift <= 0; rd_toggle <= 0;
   end else if (bits == 0 && in_data) begin
     miso_shift <= command == READ && header_ok ? read_hold : 32'b0;
     rd_toggle <= !rd_toggle;
   end else
     miso_shift <= {miso_shift[30:0], 1'b0};
 end
 assign miso = miso_shift[31];
 assign miso_oe = !cs_n && !rst;
 /* verilator lint_on SYNCASYNCNET */
 // ---------------- clk domain ----------------
 (* async_reg = "true" *) reg [2:0] wr_sync, hdr_sync, rd_sync, cs_sync, armed_sync;
 reg [15:0] read_address;
 reg fetch;
 // Commit two clocks after CS is seen high, so a final word whose toggle
 // resolved a clock late is staged first.
 reg [1:0] commit_delay;
 always @(posedge clk) begin
   if (rst) begin
     wr_sync <= 0; hdr_sync <= 0; rd_sync <= 0; cs_sync <= 3'b111; armed_sync <= 0;
     write_valid <= 0; commit_valid <= 0; address <= 0; write_data <= 0;
     read_address <= 0; read_hold <= 0; fetch <= 0; commit_delay <= 0;
   end else begin
     wr_sync <= {wr_sync[1:0], wr_toggle};
     hdr_sync <= {hdr_sync[1:0], hdr_toggle};
     rd_sync <= {rd_sync[1:0], rd_toggle};
     cs_sync <= {cs_sync[1:0], cs_n};
     armed_sync <= {armed_sync[1:0], armed};
     write_valid <= 0; fetch <= 0;
     // `armed` is static from the last SCLK edge until the next frame's first.
     commit_delay <= {commit_delay[0], cs_sync[2:1] == 2'b01 && armed_sync[2]};
     commit_valid <= commit_delay[1];
     if (wr_sync[2] != wr_sync[1]) begin
       address <= wr_address; write_data <= wr_data; write_valid <= 1;
     end else if (hdr_sync[2] != hdr_sync[1]) begin
       address <= base; read_address <= base; fetch <= 1;
     end else if (rd_sync[2] != rd_sync[1]) begin
       // A word was just loaded: fetch the next address of a burst read.
       address <= read_address + 1'b1; read_address <= read_address + 1'b1; fetch <= 1;
     end
     // Snapshot only on a fetch: SCLK samples read_hold asynchronously.
     if (fetch) read_hold <= read_data;
   end
 end
endmodule
`default_nettype wire
