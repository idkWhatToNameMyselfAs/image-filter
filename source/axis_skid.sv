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
 logic [23:0] buffer_data,
 logic buffer_user, 
 logic buffer_last,
 logic buffer_valid, //0 when empty 
 logic buffer_ready,

assign s_axis_tready = (!buffer_valid) || m_axis_tready; //can buffer accept new pixel 

//output current buffer pixel 
assign m_axis_tdata = buffer_data;
assign m_axis_tuser = buffer_user;
assign m_axis_tlast = buffer_last;
assign m_axis_tvalid = buffer_valid;

always_ff @(posedge aclk) begin
    if (!aresetn) begin 
        buffer_data <= '0; 
        buffer_user <= '0; 
        buffer_last <= '0; 
        buffer_valid <= '0; 
    end 
    
    else begin 
        //take in pixel 
        if (s_axis_tready) begin 
            buffer_valid <= s_axis_tvalid;
            if (s_axis_tvalid) begin 
                
        end 
        end
    end 
end

endmodule


