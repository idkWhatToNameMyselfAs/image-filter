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
);

    //internal wires 
    //input axis skid 
    logic [23:0] in_axis_data; 
    logic in_axis_valid; //is pixel leaving valid
    logic in_axis_ready; //can input axis skid recieve another pixel 
    logic in_axis_start; // frame start marker 
    logic in_axis_eline; // end of line marker 
    //color stage
    logic [23:0] color_data; 
    logic color_valid; 
    logic color_start;
    logic color_eline; 
    //window 
    logic [23:0] window_data; 
    logic window_valid; 
    logic window_start;
    logic window_eline;
    //kernels 
    logic signed [16:0] k1_data;
    logic signed [16:0] k2_data;
    //combine
    logic [23:0] combine_data; 
    logic combine_valid; 
    logic combine_start;
    logic combine_eline;
    //outstage 
    logic [23:0] outstage_data; 
    logic outstage_valid; 
    logic outstage_start;
    logic outstage_eline; 
    //output axis skid
    logic out_axis_ready;

    //other internal wires
    logic pipe_en; //1 - pipeline stages advance all together 
    logic drain; //can output skid accept new pixel 
    logic frame_done; //1 frame completed
    logic fram_err; //framing error
    logic gray; // 1 - greyscale, 0 - RGB
    logic [1:0] combine_mode; //pass, abs, abs_sum, sqrt
    logic invert; //1 - invert output pixel 
    logic [2:0] k1_shift; //rounding shift for k1
    logic [2:0] k2_shift; //rounding shift for k2

    logic signed [4:0] k1_coef [0:8]; //kernal 1 coefficients 
    logic signed [4:0] k2_coef [0:8]; //kernal 2 coefficients 

    assign pipe_en = out_axis_ready; 

    axis_skid uaxisinput1 (
        .aclk(aclk), .aresetn(aresetn),
        .s_axis_tdata(s_axis_tdata),
        .s_axis_tuser(s_axis_tuser),
        .s_axis_tlast(s_axis_tlast),
        .s_axis_tvalid(s_axis_tvalid),
        .s_axis_tready(s_axis_tready),

        .m_axis_tdata(in_axis_data),
        .m_axis_tuser(in_axis_start),
        .m_axis_tlast(in_axis_eline),
        .m_axis_tvalid(in_axis_valid),
        .m_axis_tready(in_axis_ready)
    );

    color_stage ucolor1(
        .clk_i(aclk), .rst_ni(aresetn), .pipe_en_i(pipe_en), .gray_i(gray),
        .data_i(in_axis_data),
        .valid_i(in_axis_valid),
        .start_i(in_axis_start),
        .eline_i(in_axis_eline),

        .data_o(color_data),
        .valid_o(color_valid),
        .start_o(color_start),
        .eline_o(color_eline)
    );


    line_window uwindow1(
        .clk_i(aclk), .rst_ni(aresetn), .pipe_en_i(pipe_en), .drain_i(drain)******,
        .data_i(color_data),
        .valid_i(color_valid),
        .start_i(color_start),
        .eline_i(color_eline),

        .data_o(window_data),
        .valid_o(window_valid),
        .start_o(window_start),
        .eline_o(window_eline)
    );

    kernel3x3 uker11 (
        .clk_i(aclk), .rst_ni(aresetn), .pipe_en_i(pipe_en),
        .data_i(window_data),
        .valid_i(window_valid),
        .start_i(window_start),
        .eline_i(window_eline),

        .coef_i(k1_coef), 
        .shift_i(k1_shift),

        .result(k1_data)
    );

    kernel3x3 uker21 (
        .clk_i(aclk), .rst_ni(aresetn), .pipe_en_i(pipe_en),
        .data_i(window_data),
        .valid_i(window_valid),
        .start_i(window_start),
        .eline_i(window_eline),

        .coef_i(k2_coef), 
        .shift_i(k2_shift),

        .result(k2_data)
    );

    
    combine ucombine1 (
        .clk_i(aclk), .rst_ni(aresetn), .pipe_en_i(pipe_en), .mode_i(combine_mode),
        .k1_i(k1_data),
        .k2_i(k2_data),
        .valid_i(window_valid),//*********
        .start_i(window_start),
        .eline_i(window_eline),

        .data_o(combine_data),
        .valid_o(combine_valid),
        .start_o(combine_start),
        .eline_o(combine_eline)
    );

out_stage uoutstage1(
        .clk_i(aclk), .rst_ni(aresetn), .pipe_en_i(pipe_en), .invert_i(invert)******,
        .data_i(combine_data),
        .valid_i(combine_valid),
        .start_i(combine_start),
        .eline_i(combine_eline),

        .data_o(outstage_data),
        .valid_o(outstage_valid),
        .start_o(outstage_start),
        .eline_o(outstage_eline)
    );


    axis_skid uaxisoutput2 (
        .aclk(aclk), .aresetn(aresetn),
        .s_axis_tdata(outstage_data),
        .s_axis_tuser(outstage_start),
        .s_axis_tlast(outstage_eline),
        .s_axis_tvalid(outstage_valid),
        .s_axis_tready(out_axis_ready),

        .m_axis_tdata(m_axis_tdata),
        .m_axis_tuser(m_axis_tuser),
        .m_axis_tlast(m_axis_tlast),
        .m_axis_tvalid(m_axis_tvalid),
        .m_axis_tready(m_axis_tready)
    );
    reg_block uregblock1 (
        .aclk(aclk), .aresetn(aresetn),
        .reg_addr(reg_addr),
        .reg_wdata(reg_wdata),
        .reg_we(reg_we),
        .reg_re(reg_re),
        .reg_rdata(reg_rdata),
        .reg_err(reg_err),

        .frame_d_i(frame_done),
        .frame_e_i(frame_err),

        .gray_o(gray),
        .combine_mode_o(combine_mode),
        .invert_o(invert),
        .k1_shift_o(k1_shift),
        .k2_shift_o(k2_shift),
        .k1coef_o(k1_coef), 
        .k2coef_o(k2_coef), 
        .irq_o(irq_o) //***************
    );
    frame_ctrl uframecntrl1 (
        .aclk(aclk), .aresetn(aresetn),
        .s_tvalid_i(s_axis_tvalid),
        .s_tready_i(s_axis_tready),
        .s_tuser_i(s_axis_tuser),
        .s_tlast_i(s_axis_tlast),

        .m_tvalid_i(m_axis_tvalid),
        .m_tready_i(m_axis_tready),
        .drain_o(drain),
        .frame_d_o(frame_done),
        .frame_e_o(fram_err) //****************
    );


endmodule 