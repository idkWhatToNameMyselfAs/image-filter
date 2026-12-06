// Frame framing check for the output stream: 256 x 256 transfers per frame
module axis_frame_checker (
  input logic aclk,
  input logic aresetn,
  input logic tuser,
  input logic tlast,
  input logic tvalid,
  input logic tready
);

  logic [15:0] count;  // transfers so far in this frame, wraps at 65,536
  logic        xfer;

  assign xfer = tvalid && tready;

  always_ff @(posedge aclk) begin
    if (!aresetn) count <= '0;
    else if (xfer) count <= count + 16'd1;
  end

  // tuser is 1 only on the first transfer of a frame
  a_tuser: assert property (
    @(posedge aclk) disable iff (!aresetn)
    xfer |-> (tuser == (count == 16'd0))
  );

  // tlast is 1 on every 256th transfer, and only then
  a_tlast: assert property (
    @(posedge aclk) disable iff (!aresetn)
    xfer |-> (tlast == (count[7:0] == 8'hFF))
  );

endmodule
