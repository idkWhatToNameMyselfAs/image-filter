// AXI4-Stream protocol checker. Attached to a port with bind.
module axis_checker (
  input logic        aclk,
  input logic        aresetn,
  input logic [23:0] tdata,
  input logic        tuser,
  input logic        tlast,
  input logic        tvalid,
  input logic        tready
);

  // Once tvalid is 1, it and the payload hold until the transfer happens
  a_hold: assert property (
    @(posedge aclk) disable iff (!aresetn)
    (tvalid && !tready) |=>
      (tvalid && $stable(tdata) && $stable(tuser) && $stable(tlast))
  );

  // tvalid is never X once reset is over
  a_no_x: assert property (
    @(posedge aclk) disable iff (!aresetn)
    !$isunknown(tvalid)
  );

    // tvalid is 0 while reset is held
  a_reset_low: assert property (
    @(posedge aclk) (!aresetn && $past(!aresetn)) |-> !tvalid
  );
  
endmodule
