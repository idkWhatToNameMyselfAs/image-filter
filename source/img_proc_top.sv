module img_proc_top (
    input logic aclk,
    input logic aresetn,
    //axis stream in  
    input logic [23:0] s_axis_tdata, // [23:16] R, [15:8] G, [7:0] B
    input logic s_axis_tuser, // 1 on the first pixel of a frame
    input logic s_axis_tlast, // 1 on the last pixel of each line
    input logic s_axis_tvalid,
    output logic s_axis_tready,
    //axis stream out
    output logic [23:0] m_axis_tdata,
    output logic m_axis_tuser,
    output logic m_axis_tlast,
    output logic m_axis_tvalid,
    input logic m_axis_tready,
    //register info 
    input logic [7:0] reg_addr,
    input logic [31:0] reg_wdata,
    input logic reg_we, // one-cycle write 
    input logic reg_re, // one-cycle read 
    output logic [31:0] reg_rdata,
    output logic reg_err, 
    output logic irq_o 
    IRQ_ENABLE














);

endmodule 