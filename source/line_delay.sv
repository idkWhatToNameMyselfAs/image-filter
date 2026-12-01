`timescale 1ns / 1ps
module line_delay #(
    parameter integer Width = 256,
    parameter integer DataWidth = 24,
    parameter integer AddrWidth = (Width > 1) ? $clog2(Width) : 1 
)(
    input logic clk_i,
    input logic write_i,
    input logic [AddrWidth-1:0] addr_i,
    input logic [DataWidth-1:0] data_i,
    output logic [DataWidth-1:0] data_o
);
logic [DataWidth-1:0] mem_q [0:Width-1];

assign data_o = mem_q[addr_i];

always_ff @( posedge clk_i ) begin
    if (write_i) begin
        mem_q[addr_i] <= data_i;
    end
end
endmodule
