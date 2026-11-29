module axis_skid (
    //axis stream in 
    input logic aclk,
    input logic aresetn,
    input logic [23:0] s_axis_tdata, // [23:16] R, [15:8] G, [7:0] B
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
logic [23:0] buffer; 

always_ff @(posedge aclk) begin
    if (!aresetn) begin 
        buffer <= '0; 
    end 
    
    else begin 
        
        if begin//buffer has space??
            if (s_axis_tready) begin //take in pixel 
                buffer[0] = s_axis_tdata[23];
            end 
        end 
        else begin 
            //buffer doesn't have space 
            s_axis_tready <= '0;
        end 
        //move pixel along 
        if (m_axis_tready && !buffer) begin 
            m_axis_tuser <= buffer[23];
            //shift everything and remove oldest pixel from buffer????
        end 
end 

endmodule


