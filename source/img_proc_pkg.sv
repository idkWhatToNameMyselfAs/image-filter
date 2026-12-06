// =============================================================================
// img_proc_pkg.sv
// Shared types and constants for the datapath. Spec: Technical Specification,
// "Interfaces" and "Arithmetic specification".
// =============================================================================
// Package constants are used by different modules; unused ones are expected.
/* verilator lint_off UNUSEDPARAM */
package img_proc_pkg;

  localparam int ImgWidth  = 256;
  localparam int ImgHeight = 256;
  localparam int PixW      = 24;   // R, G, B x 8 bits
  localparam int CoefW     = 5;    // signed kernel coefficient
  localparam int ShiftW    = 3;    // rounding shift 0..7
  localparam int SumW      = 17;   // signed kernel sum, |S| <= 36,720

  // Pixel: [23:16] R, [15:8] G, [7:0] B
  typedef struct packed {
    logic [7:0] r;
    logic [7:0] g;
    logic [7:0] b;
  } rgb_t;

  // 3x3 window of pixels, [row][col], row 0 = top, col 0 = left
  typedef rgb_t [2:0][2:0] window_t;

  // 3x3 kernel of signed coefficients, [row][col]
  typedef logic signed [CoefW-1:0] coef_t;
  typedef coef_t [2:0][2:0] kernel_t;

  // Signed kernel output for one lane, and for all three lanes ([2]=R, [1]=G, [0]=B)
  typedef logic signed [SumW-1:0] sum_t;
  typedef sum_t [2:0] sum3_t;

  // Active settings, loaded from the register block's shadow copies on the tuser pixel
  typedef struct packed {
    logic                            gray;
    kernel_t                         k1;
    logic [ShiftW-1:0]               k1_shift;
    kernel_t                         k2;
    logic [ShiftW-1:0]               k2_shift;
    img_proc_regs_pkg::combine_mode_e mode;
    logic                            invert;
  } cfg_t;

  // Frame controller state codes (STATUS[6:4])
  typedef enum logic [2:0] {
    FrameIdle    = 3'd0,
    FrameReceive = 3'd1,
    FrameDrain   = 3'd2,
    FrameDone    = 3'd3
  } frame_state_e;

endpackage
/* verilator lint_on UNUSEDPARAM */
