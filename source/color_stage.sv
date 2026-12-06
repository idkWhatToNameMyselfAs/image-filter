// color_stage: RGB passthrough or RGB -> gray (Member 5)
//   gray_i = 0: out = (R, G, B)
//   gray_i = 1: Y = (77R + 150G + 29B + 128) >> 8, out = (Y, Y, Y)
// Latency 2 enabled cycles. Every register advances only while en_i = 1;
// sof/eol/valid travel with the pixel.
// Pixel packing: [23:16] R, [15:8] G, [7:0] B.

module color_stage (
  input  logic        clk_i,
  input  logic        rst_ni,
  input  logic        en_i,
  input  logic        gray_i,

  input  logic        valid_i,
  input  logic [23:0] rgb_i,
  input  logic        sof_i,
  input  logic        eol_i,

  output logic        valid_o,
  output logic [23:0] rgb_o,
  output logic        sof_o,
  output logic        eol_o
);

  // Stage 1: three weighted products plus the original pixel
  logic [14:0] r_prod_q;   // 77  * 255 = 19,635
  logic [15:0] g_prod_q;   // 150 * 255 = 38,250
  logic [12:0] b_prod_q;   // 29  * 255 =  7,395
  logic [23:0] rgb_q;
  logic        valid_q, sof_q, eol_q;

  // Stage 2: sum, round, select
  logic [15:0] y_sum;      // max 65,280 + 128 = 65,408 < 2^16
  logic [7:0]  y;

  always_comb begin
    y_sum = 16'(r_prod_q) + 16'(g_prod_q) + 16'(b_prod_q) + 16'd128;
    y     = 8'(y_sum >> 8);
  end

  // Datapath registers (no reset needed)
  always_ff @(posedge clk_i) begin
    if (en_i) begin
      r_prod_q <= 15'(rgb_i[23:16] * 7'd77);
      g_prod_q <= 16'(rgb_i[15:8]  * 8'd150);
      b_prod_q <= 13'(rgb_i[7:0]   * 5'd29);
      rgb_q    <= rgb_i;
      rgb_o    <= gray_i ? {y, y, y} : rgb_q;
    end
  end

  // Control registers
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      {valid_q, sof_q, eol_q} <= '0;
      {valid_o, sof_o, eol_o} <= '0;
    end else if (en_i) begin
      {valid_q, sof_q, eol_q} <= {valid_i, sof_i, eol_i};
      {valid_o, sof_o, eol_o} <= {valid_q, sof_q, eol_q};
    end
  end

endmodule
