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
 logic [23:0] buffer_data;
 logic buffer_user;
 logic buffer_last;
 logic buffer_valid; //0 when empty 
 logic buffer_ready;

 logic [23:0] backup_data;
 logic backup_user;
 logic backup_last;
 logic backup_valid; //0 when empty 
 logic backup_ready;

always_ff @(posedge aclk) begin
    if (!aresetn) begin 
        buffer_data <= '0; 
        buffer_user <= '0; 
        buffer_last <= '0; 
        buffer_valid <= '0; 
        backup_data <= '0; 
        backup_user <= '0; 
        backup_last <= '0; 
        backup_valid <= '0; 
    end
    
    else begin 
        //output backup if needed
        if (backup_valid) begin 
            if (m_axis_tready) begin 
                m_axis_tdata <= backup_data; 
                backup_valid <= '0;
            end 
        end
        //store incominig pixel in buffer or backup
        else if (s_axis_tvalid) begin
            if (!buffer_valid || m_axis_tready) begin 
                buffer_data <= s_axis_tdata;
                buffer_valid <= 1; 
            end 
            else begin 
                backup_data <= s_axis_tdata;
                backup_valid <= 1; 
            end 
        end
        else if (m_axis_tready & buffer_valid) begin
                m_axis_tdata <= buffer_data; 
                buffer_valid <= '0;
        end 
    end 
end

endmodule


