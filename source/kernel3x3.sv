// =============================================================================
// kernel3x3.sv
// Programmable 3x3 kernel, applied to each lane (R, G, B) separately:
//     S   = sum over r, c of K[r][c] * w[r][c]        (K signed 5-bit, w unsigned 8-bit)
//     out = S                                   if SHIFT = 0
//     out = (S + (1 << (SHIFT-1))) >>> SHIFT    if SHIFT > 0   (round half up)
// Output signed 17-bit per lane, not clamped (|S| <= 9 * 255 * 16 = 36,720).
//
// Latency 6 enabled cycles:
//     1 multiply  ->  2..5 adder tree 9 -> 5 -> 3 -> 2 -> 1  ->  6 round and shift
//
// Owner:  Member 1 (combinational team)
// Spec:   Technical Specification, "Arithmetic specification" -> "Kernel unit"
// =============================================================================
module kernel3x3
  import img_proc_pkg::*;
(
  input  logic              clk_i,
  input  logic              rst_ni,
  input  logic              en_i,      // global pipeline enable (pipe_en)
  input  logic              valid_i,
  input  logic              sof_i,
  input  logic              eol_i,
  input  window_t           window_i,  // [row][col] pixels
  input  kernel_t           kernel_i,  // [row][col] signed coefficients (active setting)
  input  logic [ShiftW-1:0] shift_i,   // rounding shift 0..7 (active setting)
  output logic              valid_o,
  output logic              sof_o,
  output logic              eol_o,
  output sum3_t             sum_o      // signed 17-bit per lane, [2]=R [1]=G [0]=B
);

  localparam int Latency = 6;

  // All intermediate values are kept at the full 17-bit sum width: simple, and wide
  // enough for every partial sum (each is bounded by the final |S| <= 36,720).
  logic [27*SumW-1:0] prod_d;   // 27 products, lane l / tap i at [(9*l + i)*SumW +: SumW]
  sum_t prod_q [3][9];   // stage 1
  sum_t s2_q   [3][5];   // stage 2
  sum_t s3_q   [3][3];   // stage 3
  sum_t s4_q   [3][2];   // stage 4
  sum_t s5_q   [3];      // stage 5
  sum3_t out_q;          // stage 6

  logic [Latency-1:0] valid_q, sof_q, eol_q;

  // One lane of a pixel: lane 2 = R, 1 = G, 0 = B (the sum3_t index order).
  function automatic logic [7:0] lane_of(rgb_t p, int lane);
    return (lane == 2) ? p.r : (lane == 1) ? p.g : p.b;
  endfunction

  // Round half up and shift; arithmetic shift keeps the sign.
  function automatic sum_t round_shift(sum_t s, logic [ShiftW-1:0] sh);
    logic signed [SumW:0] t;
    if (sh == '0) return s;
    t = (SumW+1)'(s) + ((SumW+1)'(1) <<< (sh - 1'b1));
    return sum_t'(t >>> sh);
  endfunction

  // Stage 1 products, built with genvar loops so every index is a constant. $signed is
  // needed: some simulators (Icarus) drop the signedness of a packed-array element.
  for (genvar l = 0; l < 3; l++) begin : gen_lane
    for (genvar r = 0; r < 3; r++) begin : gen_row
      for (genvar c = 0; c < 3; c++) begin : gen_col
        assign prod_d[(9*l + 3*r + c)*SumW +: SumW] =
            sum_t'($signed(kernel_i[r][c])) * sum_t'({1'b0, lane_of(window_i[r][c], l)});
      end
    end
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      valid_q <= '0;
      sof_q   <= '0;
      eol_q   <= '0;
    end else if (en_i) begin
      valid_q <= {valid_q[Latency-2:0], valid_i};
      sof_q   <= {sof_q[Latency-2:0], sof_i};
      eol_q   <= {eol_q[Latency-2:0], eol_i};
    end
  end

  always_ff @(posedge clk_i) begin
    if (en_i) begin
      for (int l = 0; l < 3; l++) begin
        for (int i = 0; i < 9; i++) prod_q[l][i] <= sum_t'(prod_d[(9*l + i)*SumW +: SumW]);
        for (int i = 0; i < 4; i++) s2_q[l][i] <= prod_q[l][2*i] + prod_q[l][2*i + 1];
        s2_q[l][4] <= prod_q[l][8];
        s3_q[l][0] <= s2_q[l][0] + s2_q[l][1];
        s3_q[l][1] <= s2_q[l][2] + s2_q[l][3];
        s3_q[l][2] <= s2_q[l][4];
        s4_q[l][0] <= s3_q[l][0] + s3_q[l][1];
        s4_q[l][1] <= s3_q[l][2];
        s5_q[l]    <= s4_q[l][0] + s4_q[l][1];
        out_q[l]   <= round_shift(s5_q[l], shift_i);
      end
    end
  end

  assign valid_o = valid_q[Latency-1];
  assign sof_o   = sof_q[Latency-1];
  assign eol_o   = eol_q[Latency-1];
  assign sum_o   = out_q;

endmodule
