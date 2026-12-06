// isqrt: root = floor(sqrt(rad)), 32-bit unsigned in, 16-bit out (Member 5, Hard tier)
// Digit-by-digit (restoring) square root, one result bit per stage.
// Latency 16 enabled cycles, one input per clock; holds while en_i = 0.
//
// Stage s handles bit pair k = 15 - s of rad:
//   rem   = (rem << 2) | rad[2k+1:2k]
//   trial = (root << 2) | 1
//   if (rem >= trial) { rem -= trial; root = (root << 1) | 1 } else root = root << 1

module isqrt (
  input  logic        clk_i,
  input  logic        rst_ni,
  input  logic        en_i,

  input  logic        valid_i,
  input  logic [31:0] rad_i,

  output logic        valid_o,
  output logic [15:0] root_o
);

  localparam int unsigned Stages = 16;

  // rem never exceeds 2 * root <= 2^17, so 18 bits hold it; 19 bits hold rem << 2 | 2 bits
  logic [17:0] rem_q   [Stages];
  logic [15:0] root_q  [Stages];
  logic [31:0] rad_q   [Stages];   // remaining radicand bits, shifted left 2 per stage
  logic        valid_q [Stages];

  for (genvar s = 0; s < Stages; s++) begin : g_stage
    logic [17:0] rem_in;
    logic [15:0] root_in;
    logic [31:0] rad_in;
    logic        valid_in;
    logic [19:0] rem_sh;
    logic [19:0] trial;
    logic        take;

    if (s == 0) begin : g_first
      assign rem_in   = '0;
      assign root_in  = '0;
      assign rad_in   = rad_i;
      assign valid_in = valid_i;
    end else begin : g_next
      assign rem_in   = rem_q[s-1];
      assign root_in  = root_q[s-1];
      assign rad_in   = rad_q[s-1];
      assign valid_in = valid_q[s-1];
    end

    always_comb begin
      rem_sh = {rem_in, rad_in[31:30]};
      trial  = {2'b00, root_in, 2'b01};
      take   = (rem_sh >= trial);
    end

    always_ff @(posedge clk_i) begin
      if (en_i) begin
        rem_q[s]  <= take ? 18'(rem_sh - trial) : rem_sh[17:0];
        root_q[s] <= {root_in[14:0], take};
        rad_q[s]  <= {rad_in[29:0], 2'b00};
      end
    end

    always_ff @(posedge clk_i or negedge rst_ni) begin
      if (!rst_ni) begin
        valid_q[s] <= 1'b0;
      end else if (en_i) begin
        valid_q[s] <= valid_in;
      end
    end
  end

  assign root_o  = root_q[Stages-1];
  assign valid_o = valid_q[Stages-1];

endmodule
