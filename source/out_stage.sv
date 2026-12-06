// out_stage: optional inversion, out = invert ? 255 - v : v per lane (Member 5)
// Latency 1 enabled cycle; holds while en_i = 0.
// Pixel packing: [23:16] R, [15:8] G, [7:0] B.

module out_stage (
  input  logic        clk_i,
  input  logic        rst_ni,
  input  logic        en_i,
  input  logic        invert_i,

  input  logic        valid_i,
  input  logic [23:0] rgb_i,
  input  logic        sof_i,
  input  logic        eol_i,

  output logic        valid_o,
  output logic [23:0] rgb_o,
  output logic        sof_o,
  output logic        eol_o
);

  // 255 - v is the same as ~v for an 8-bit lane
  always_ff @(posedge clk_i) begin
    if (en_i) begin
      rgb_o <= invert_i ? ~rgb_i : rgb_i;
    end
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      {valid_o, sof_o, eol_o} <= '0;
    end else if (en_i) begin
      {valid_o, sof_o, eol_o} <= {valid_i, sof_i, eol_i};
    end
  end

endmodule
