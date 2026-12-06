// Register map: the only place register addresses and reset values are defined.
// Spec: "Register map".
package img_proc_regs_pkg;

  // Byte addresses
  localparam logic [7:0] IdAddr          = 8'h00;
  localparam logic [7:0] VersionAddr     = 8'h04;
  localparam logic [7:0] CtrlAddr        = 8'h08;
  localparam logic [7:0] StatusAddr      = 8'h0C;
  localparam logic [7:0] IrqEnableAddr   = 8'h10;
  localparam logic [7:0] ColorAddr       = 8'h14;
  localparam logic [7:0] CombineAddr     = 8'h18;
  localparam logic [7:0] K1ShiftAddr     = 8'h1C;
  localparam logic [7:0] K1Row0Addr      = 8'h20;
  localparam logic [7:0] K1Row1Addr      = 8'h24;
  localparam logic [7:0] K1Row2Addr      = 8'h28;
  localparam logic [7:0] K2ShiftAddr     = 8'h2C;
  localparam logic [7:0] K2Row0Addr      = 8'h30;
  localparam logic [7:0] K2Row1Addr      = 8'h34;
  localparam logic [7:0] K2Row2Addr      = 8'h38;
  localparam logic [7:0] FrameCountAddr  = 8'h40;
  localparam logic [7:0] LatencyAddr     = 8'h44;
  localparam logic [7:0] FrameCyclesAddr = 8'h48;
  localparam logic [7:0] StallCyclesAddr = 8'h4C;
  localparam logic [7:0] ScratchAddr     = 8'h50;

  // Reset values that are not zero
  localparam logic [31:0] IdReset      = 32'h494D_4750;
  localparam logic [31:0] VersionReset = 32'h0000_0100;
  localparam logic [31:0] K1Row1Reset  = 32'h0000_0100;

  // COMBINE register, MODE field
  typedef enum logic [1:0] {
    CombinePass   = 2'd0,
    CombineAbs    = 2'd1,
    CombineAbsSum = 2'd2,
    CombineSqrt   = 2'd3
  } combine_mode_e;

endpackage
