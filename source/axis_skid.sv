module axis_skid (
    //axis stream in 
    input logic aclk,
    input logic aresetn,
    input logic [23:0] s_axis_tdata,
    input logic s_axis_tuser, 
    input logic s_axis_tlast,
    input logic s_axis_tvalid,
    output logic s_axis_tready,
    //axis stream out
    output logic [23:0] m_axis_tdata,
    output logic m_axis_tuser,
    output logic m_axis_tlast,
    output logic m_axis_tvalid,
    input logic m_axis_tready
);
typedef struct packed {
    logic [23:0] data;
    logic user;
    logic last;
} pixel;
//define main buffer 
pixel buffer;
logic buffer_valid; 
//define backup buffer
pixel backup;
logic backup_valid; 
//define next state main buffer
pixel temp_buffer;
logic temp_buffer_valid; 
//define next state backup buffer
pixel temp_backup;
logic temp_backup_valid; 


//assign the incoming pixel to a struct
pixel input_pixel;
assign input_pixel = '{data: s_axis_tdata, user: s_axis_tuser, last: s_axis_tlast};

//incoming pixel is ready when backup is empty
assign s_axis_tready = !backup_valid; 
//copy buffer data to outstream
assign m_axis_tdata = buffer.data;
assign m_axis_tuser = buffer.user;
assign m_axis_tlast = buffer.last;
assign m_axis_tvalid = buffer_valid;

//calculate the next step 
always_comb begin 
    //set current and next states as equal
    temp_buffer = buffer;
    temp_buffer_valid = buffer_valid;

    temp_backup = backup;
    temp_backup_valid = backup_valid;

    //when backup has a pixel move it to buffer
    if (backup_valid) begin 
        if (m_axis_tready) begin 
            temp_buffer = backup;
            temp_backup_valid = 1'b0;
            temp_buffer_valid = 1'b1;
        end
    end
    //move pixel when instream has incoming pixel & either 
    //the buffer's empty or the output's ready
    else if (s_axis_tvalid) begin 
        if (!buffer_valid || m_axis_tready) begin 
            temp_buffer = input_pixel;
            temp_buffer_valid = 1'b1;
        end    
        else begin 
            temp_backup = input_pixel;
            temp_backup_valid = 1'b1;
        end
    end
    //if downstream is ready set buffer to empty 
    else if(m_axis_tready) begin 
        temp_buffer_valid = 1'b0;
    end
end

always_ff @(posedge aclk or negedge aresetn) begin
    
    //on reset clear flags
    if (!aresetn) begin  
        buffer_valid <= 1'b0; 
        backup_valid <= 1'b0; 
    end
    //if not reset update buffer and backup flags 
    else begin 
        buffer_valid <= temp_buffer_valid;
        backup_valid <= temp_backup_valid;
    end 
end
always_ff @(posedge aclk) begin
// update data transfer 
    buffer <= temp_buffer; 
    backup <= temp_backup;  
end

endmodule


