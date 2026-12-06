module kernel3x3 #(
  parameter int unsigned CoeffWidth = img_proc_pkg::CoefW,
  parameter int unsigned LaneCount = 3,
  localparam int unsigned ResultWidth = 8 + CoeffWidth + $clog2(9)
) (
  input  logic clk_i,
  input  logic rst_ni,
  input  logic en_i,
  input  logic valid_i,
  input  logic sof_i,
  input  logic eol_i,
  input  logic [8:0][LaneCount-1:0][7:0] window_i,
  input  logic [8:0][CoeffWidth-1:0] kernel_i,
  input  logic [2:0] shift_i,
  output logic valid_o,
  output logic sof_o,
  output logic eol_o,
  output logic [LaneCount-1:0][ResultWidth-1:0] sum_o
);

  logic [5:0] valid_q, sof_q, eol_q;
  logic [4:0][2:0] shift_q;

  // Pass control signals through the six pipeline stages.
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      valid_q <= '0;
      sof_q <= '0;
      eol_q <= '0;
    end else if (en_i) begin
      valid_q <= {valid_q[4:0], valid_i};
      sof_q <= {sof_q[4:0], sof_i & valid_i};
      eol_q <= {eol_q[4:0], eol_i & valid_i};
    end
  end

  assign valid_o = valid_q[5];
  assign sof_o = sof_q[5];
  assign eol_o = eol_q[5];

  always_ff @(posedge clk_i) begin
    if (en_i)
      shift_q <= {shift_q[3:0], shift_i};
  end

  // Repeat the same math for each color channel.
  for (genvar lane = 0; lane < LaneCount; lane++) begin : gen_lane
    logic signed [ResultWidth-1:0] p [9], s2 [5], s3 [3], s4 [2];
    logic signed [ResultWidth-1:0] s5, result;

    always_ff @(posedge clk_i) begin
      if (en_i) begin
        // Stage 1: multiply pixels by coefficients.
        for (int i = 0; i < 9; i++)
          p[i] <= ResultWidth'($signed({1'b0, window_i[i][lane]})) *
                  ResultWidth'($signed(kernel_i[i]));

        // Stages 2-5: add all nine products.
        for (int i = 0; i < 4; i++)
          s2[i] <= p[2*i] + p[2*i+1];
        s2[4] <= p[8];

        s3[0] <= s2[0] + s2[1];
        s3[1] <= s2[2] + s2[3];
        s3[2] <= s2[4];

        s4[0] <= s3[0] + s3[1];
        s4[1] <= s3[2];
        s5 <= s4[0] + s4[1];

        // Stage 6: round and shift.
        if (shift_q[4] == 0)
          result <= s5;
        else
          result <= (s5 + (ResultWidth'(1) <<< (shift_q[4] - 3'd1)))
                    >>> shift_q[4];
      end
    end

    assign sum_o[lane] = result;
  end
endmodule
