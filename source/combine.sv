// combine: merge the two kernel sums per lane, then clamp to 0..255 (Member 5)
//   mode 0 PASS    clamp(A)
//   mode 1 ABS     clamp(|A|)
//   mode 2 ABS_SUM clamp(|A| + |B|)
//   mode 3 SQRT    clamp(isqrt(A^2 + B^2))   (only when UseSqrt = 1)
// Every mode has the same latency: 2 enabled cycles (Core), 18 with UseSqrt = 1.
//   stage 1        : linear value (PASS/ABS/ABS_SUM) and A^2 + B^2
//   stages 2..17   : isqrt, with the linear value delayed alongside (UseSqrt = 1 only)
//   last stage     : select, clamp, register
// a_i / b_i: three signed 17-bit lane sums, lane i in bits [17i +: 17].
// rgb_o: three 8-bit lanes, lane i in bits [8i +: 8] (same lane order as a_i / b_i).

module combine #(
  parameter bit UseSqrt = 1'b0
) (
  input  logic        clk_i,
  input  logic        rst_ni,
  input  logic        en_i,
  input  logic [1:0]  mode_i,

  input  logic        valid_i,
  input  logic [50:0] a_i,
  input  logic [50:0] b_i,
  input  logic        sof_i,
  input  logic        eol_i,

  output logic        valid_o,
  output logic [23:0] rgb_o,
  output logic        sof_o,
  output logic        eol_o
);

  localparam logic [1:0] ModePass   = 2'd0;
  localparam logic [1:0] ModeAbs    = 2'd1;
  localparam logic [1:0] ModeAbsSum = 2'd2;
  localparam logic [1:0] ModeSqrt   = 2'd3;

  localparam int unsigned Lanes      = 3;
  localparam int unsigned SqrtStages = 16;

  // ---------------------------------------------------------------- stage 1
  // |A| + |B| <= 73,440 needs 18 bits unsigned; signed linear value: 19 bits
  logic signed [18:0] lin_d   [Lanes];
  logic        [31:0] rad_d   [Lanes];   // A^2 + B^2 <= 2,696,716,800 < 2^32
  logic signed [18:0] lin_q   [Lanes];
  logic        [31:0] rad_q   [Lanes];
  logic               sqrt_q;          // this pixel uses the square-root result
  logic               valid_q, sof_q, eol_q;

  for (genvar l = 0; l < Lanes; l++) begin : g_lin
    logic signed [16:0] a, b;
    logic        [16:0] abs_a, abs_b;
    logic        [33:0] a_sq, b_sq;

    always_comb begin
      a     = $signed(a_i[17*l +: 17]);
      b     = $signed(b_i[17*l +: 17]);
      abs_a = a[16] ? 17'(-a) : 17'(a);   // |-65,536| never occurs: |sum| <= 36,720
      abs_b = b[16] ? 17'(-b) : 17'(b);
      a_sq  = 34'(abs_a) * 34'(abs_a);
      b_sq  = 34'(abs_b) * 34'(abs_b);
      rad_d[l] = 32'(a_sq + b_sq);

      unique case (mode_i)
        ModePass:   lin_d[l] = 19'(a);
        ModeAbs:    lin_d[l] = $signed({2'b00, abs_a});
        ModeAbsSum,
        ModeSqrt:   lin_d[l] = $signed({1'b0, 18'(abs_a) + 18'(abs_b)});  // SQRT uses this only w/o UseSqrt
        default:    lin_d[l] = '0;
      endcase
    end
  end

  always_ff @(posedge clk_i) begin
    if (en_i) begin
      lin_q <= lin_d;
      rad_q <= rad_d;
      sqrt_q <= UseSqrt && (mode_i == ModeSqrt);
    end
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      {valid_q, sof_q, eol_q} <= '0;
    end else if (en_i) begin
      {valid_q, sof_q, eol_q} <= {valid_i, sof_i, eol_i};
    end
  end

  // ------------------------------------------------ stages 2..17 (optional)
  logic signed [18:0] lin_late  [Lanes];
  logic        [15:0] root_late [Lanes];
  logic               sqrt_late, valid_late, sof_late, eol_late;

  if (UseSqrt) begin : g_sqrt
    // Delay line for everything that is not the square root
    logic signed [18:0] lin_dly  [SqrtStages][Lanes];
    logic        [3:0]  ctl_dly  [SqrtStages];      // {sqrt, sof, eol, valid}

    always_ff @(posedge clk_i) begin
      if (en_i) begin
        lin_dly[0] <= lin_q;
        for (int unsigned i = 1; i < SqrtStages; i++) lin_dly[i] <= lin_dly[i-1];
      end
    end

    always_ff @(posedge clk_i or negedge rst_ni) begin
      if (!rst_ni) begin
        for (int unsigned i = 0; i < SqrtStages; i++) ctl_dly[i] <= '0;
      end else if (en_i) begin
        ctl_dly[0] <= {sqrt_q, sof_q, eol_q, valid_q};
        for (int unsigned i = 1; i < SqrtStages; i++) ctl_dly[i] <= ctl_dly[i-1];
      end
    end

    logic [Lanes-1:0] root_valid;   // equals ctl_dly valid; kept for the unit's own interface
    logic             unused_root_valid;
    assign unused_root_valid = ^root_valid;

    for (genvar l = 0; l < Lanes; l++) begin : g_root
      isqrt u_isqrt (
        .clk_i,
        .rst_ni,
        .en_i,
        .valid_i (valid_q),
        .rad_i   (rad_q[l]),
        .valid_o (root_valid[l]),
        .root_o  (root_late[l])
      );
    end

    assign lin_late = lin_dly[SqrtStages-1];
    assign {sqrt_late, sof_late, eol_late, valid_late} = ctl_dly[SqrtStages-1];
  end else begin : g_no_sqrt
    assign lin_late   = lin_q;
    assign sqrt_late  = sqrt_q;   // always 0 here: UseSqrt = 0
    assign {sof_late, eol_late, valid_late} = {sof_q, eol_q, valid_q};
    for (genvar l = 0; l < Lanes; l++) begin : g_tie
      assign root_late[l] = '0;
      logic unused_rad;
      assign unused_rad = ^rad_q[l];
    end
  end

  // ------------------------------------------------------------ last stage
  logic [7:0] clamped [Lanes];

  for (genvar l = 0; l < Lanes; l++) begin : g_clamp
    always_comb begin
      if (sqrt_late) begin
        clamped[l] = (root_late[l] > 16'd255) ? 8'd255 : root_late[l][7:0];
      end else if (lin_late[l] < 0) begin
        clamped[l] = 8'd0;
      end else if (lin_late[l] > 19'sd255) begin
        clamped[l] = 8'd255;
      end else begin
        clamped[l] = lin_late[l][7:0];
      end
    end

    always_ff @(posedge clk_i) begin
      if (en_i) rgb_o[8*l +: 8] <= clamped[l];
    end
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      {valid_o, sof_o, eol_o} <= '0;
    end else if (en_i) begin
      {valid_o, sof_o, eol_o} <= {valid_late, sof_late, eol_late};
    end
  end

endmodule
