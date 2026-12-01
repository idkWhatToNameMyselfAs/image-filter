`timescale 1ns/1ps

module line_window #(
    parameter integer Width = 256,
    parameter integer Height = 256,
    parameter integer DataWidth = 24
)(
    input logic clk_i,
    input logic rst_ni, // n means that 0 -> reset
    input logic clear_i,
    input logic pipe_en_i, // enable input for the pipeline -> controls if the overall pipeline advances, prevents updates on posedge
    input logic in_valid_i, // invalid input prevents accepting a real pixel, internal draining may still occur
    input logic [DataWidth-1:0] pixel_i, // newest incoming pixel (becomes bottom_i)
    output logic in_ready_o, // communicates readiness for a new pixel
    output wire [9*DataWidth-1:0] window_o, // 9 pixels packed together to apply filters etc.
    output logic valid_o, //signal that marks (1) a usable window
    output logic sof_o, // Indicates first pixel of image frame
    output logic eol_o, // indicates last "                  "
    output logic draining_o, // finishing processing at edges with replication
    output logic drain_done_o // all windows generated
);

localparam integer Pixels = Width * Height;
localparam integer ColBits = Width > 1 ? $clog2(Width) : 1;
localparam integer RowBits = Height >1 ? $clog2(Height) : 1;
localparam integer CountBits = $clog2(Pixels +1); // +1 to represent the total # of pixels processed
localparam integer DrainBits = $clog2(Width+2); // +2 Because Drain uses the nonexistent pixels (replicated)
wire [DataWidth-1:0] row1_tap, row2_tap;
wire [DataWidth-1:0] h_q [0:8];
logic [DataWidth-1:0] tap [0:2];
logic [DataWidth-1:0] window_q [0:8];

for (genvar s = 0; s < 9; s = s + 1) begin: gen_pack
    assign window_o[DataWidth*s +: DataWidth] = window_q[s];
end

logic [ColBits-1:0] in_x_q, out_x_q, sample_col; // column coordinate of incoming and outgoing pixel, sample col is in_x until drain where it switches to that
logic [RowBits-1:0] in_y_q; // row coordinate of incoming pixel
logic [CountBits-1:0] received_q, generated_q; // counters for pixels received and windows output respectively
logic [DrainBits-1:0] drain_q; // counter that tracks how far we've progressed through the draining phase
logic real_step, drain_step, tap_step, emit_window, right_edge; // Answer respectively: real pixel accepted? are we draining? should we advance horizontal storage?

line_delay #(
    .Width(Width),
    .DataWidth(DataWidth)
    ) u_row1 ( // Previous row (middle of 3x3)
        .clk_i(clk_i), // connect the child input of clk to the parent clk
        .write_i(real_step),
        .addr_i(sample_col),
        .data_i(pixel_i),
        .data_o(row1_tap) //rouw1_tap becomes what child's data_o becomes -> return data_o is row1_tap
    );
line_delay #(
    .Width(Width),
    .DataWidth(DataWidth)    
) u_row2 ( // Two rows ago (Previous of previous, think top row of 3x3)
    .clk_i(clk_i),
        .write_i(real_step),
        .addr_i(sample_col),
        .data_i(row1_tap),
        .data_o(row2_tap)
);

window_columns #(
    .DataWidth(DataWidth)
) u_columns ( // Construct 3x3
    .clk_i(clk_i),
    .step_i(tap_step),
    .first_col_i(sample_col == '0),
    .top_i(tap[0]),
    .middle_i(tap[1]),
    .bottom_i(tap[2]),
    .columns_o(h_q)
);

always_comb begin
    if (drain_step) begin
        tap[0] = row2_tap; // tap[0] is the selected top pixel
        tap[1] = row1_tap; // 1 tap is the pixel from one row ago, at selected column, comes from first line delay instance
        tap[2] = row1_tap; // tap[2] is the selected bottom pixel
    end else begin
        tap[1] = (in_y_q == '0) ? pixel_i : row1_tap; //both these two rows (this line and the one below) look at if we are near the top to decide what pixels to use
        tap[0] = (in_y_q == '0 || in_y_q == 1) ? tap[1] : row2_tap;
        tap[2] = pixel_i;
    end
end

always_ff @( posedge clk_i ) begin 
    if (emit_window) begin
        for (integer r = 0; r < 3; r = r + 1) begin
            if (right_edge) begin
                window_q[3*r] <= h_q[3*r+1];
                window_q[3*r+1] <= h_q[3*r+2];
                window_q[3*r+2] <= h_q[3*r+2]; // At right edge so replicate the last column again
            end else begin
                window_q[3*r] <= sample_col == 1 ? h_q[3*r+2] : h_q[3*r+1];
                window_q[3*r+1] <= h_q[3*r+2];
                window_q[3*r+2] <= tap[r];
            end
        end
    end
end

always_comb begin
    in_ready_o = rst_ni && pipe_en_i && !clear_i && (received_q <CountBits'(Pixels)); // What conditions need to be true to be ready to accept a pixel
    real_step = in_valid_i && in_ready_o; // Accept a real pixel when we have a valid pixel incoming and we are ready to receive it (handshake-> both hands have to be extended)
    draining_o = (received_q == CountBits'(Pixels)) && !(generated_q == CountBits'(Pixels)); // Draining signal is output when : we have received the last pixel (#received = #) and we haven't generated all windows yet
    drain_done_o = generated_q == CountBits'(Pixels);
    drain_step = rst_ni && !clear_i && pipe_en_i && draining_o;
    tap_step = real_step || (drain_step && (drain_q < DrainBits'(Width))); // move storage in h_q to the right if we get a real pixel or if we are draining and haven't drained all pixels yet
    emit_window = (real_step && received_q >= CountBits'(Width + 1)) || drain_step; // output a window when we get a real pixel and we have one real row to work with in line buffer 1 (middle one) OR when we're draining
    right_edge = (real_step && in_x_q == '0) || (drain_step && ((drain_q == '0) || (drain_q == DrainBits'(Width)))); // We are at a right edge when the latest column inputted is 0 (starting new row) and we have a real pixel coming in or if we're draining and and we've just started or ended draining (right edge refers to output windows position)
    sample_col = in_x_q; // Gives sample_col its normal value from current real-input column
    if (drain_q < DrainBits'(Width) && drain_step) sample_col = ColBits'(drain_q); // Once draining sample_col updates through drain_q
end

always_ff @( posedge clk_i or negedge rst_ni ) begin
    if (!rst_ni) begin
        {received_q, generated_q, in_x_q, in_y_q, out_x_q, drain_q, valid_o, sof_o, eol_o} <= '0;
    end else if (clear_i) begin
        {received_q, generated_q, in_x_q, in_y_q, out_x_q, drain_q, valid_o, sof_o, eol_o} <= '0;
    end else if (pipe_en_i) begin
        valid_o <= emit_window;
        sof_o <= emit_window && generated_q == 0; // frame starts when we can first legally make a window and haven't made any windows yet
        eol_o <= emit_window && (out_x_q == ColBits'(Width-1)); // line ends when we can still make a window and if we are at the last pixel of the row
        if (real_step) begin
            received_q <= received_q + CountBits'(1);
            if (in_x_q == ColBits'(Width-1)) begin // if we've accepted the last pixel in the row...
                in_x_q <= 0;
                if (in_y_q != RowBits'(Height-1)) in_y_q <= in_y_q + RowBits'(1); // if we haven't yet gone through all rows increment by one
            end else in_x_q <= in_x_q + ColBits'(1); // if we haven't accepted the last pixel in the row then increment the column by 1
            end
            if (drain_step) drain_q <= drain_q + DrainBits'(1);
            if (emit_window) begin
                generated_q <= generated_q + CountBits'(1);
                if (out_x_q == ColBits'(Width-1)) out_x_q <= 0; // reset the output column coordinate to 0 after generating the last window in a row, generated_q tracks overall output progress
                else out_x_q <= out_x_q + ColBits'(1); // if we haven't reached the last column then increment the column by 1
            end
        end
end

endmodule
