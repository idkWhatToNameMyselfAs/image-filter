`timescale 1ns/1ps
module window_columns #(
    parameter integer DataWidth = 24
)(
    input logic clk_i, 
    input logic step_i, // Tells module when to advance window
    input logic first_col_i, // Tells module that a new image row is beginning
    input logic [DataWidth-1:0] top_i, // incoming pixel from 2 rows above (think top right in a 3x3)
    input logic [DataWidth-1:0] middle_i,
    input logic [DataWidth-1:0] bottom_i,
    output logic [DataWidth-1:0] columns_o [0:8]
);

wire [DataWidth-1:0] taps [0:2];

assign taps[0] = top_i;
assign taps[1] = middle_i;
assign taps[2] = bottom_i;

always_ff @( posedge clk_i ) begin 
    if (step_i > 0) begin
        for (integer r = 0; r < 3; r = r + 1) begin
            if (first_col_i) begin
                columns_o[3*r] <= taps[r]; // Assigning each row to a column, (think 3x3 with 0,1,2 ; 3,4,5 ; 6,7,8) Where r is the row
                columns_o[3*r+1] <= taps[r];
                columns_o[3*r+2] <= taps[r];
            end else begin
                columns_o[3*r] <= columns_o[3*r+1]; // Takes the last "middle" element and moves it to the left, (new_pos <- old_pos)
                columns_o[3*r+1] <= columns_o[3*r+2];
                columns_o[3*r+2] <= taps[r]; // rightmost is the newest value, processing the image left to right
            end
        end
    end
end
endmodule
