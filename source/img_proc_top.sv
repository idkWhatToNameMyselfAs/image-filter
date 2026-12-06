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
    logic [215:0] window_data; 
    logic window_valid; 
    logic window_start;
    logic window_eline;
    //kernels 
    logic [50:0] k1_data;
    logic [50:0] k2_data;
    logic k1_valid;
    logic k1_start;
    logic k1_eline;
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
    logic sof_err; //start of frame error 
    logic eol_err; //end of line error 
    logic busy;
    logic load_active;
    logic enable;
    logic soft_reset;
    logic [31:0] frame_count;
    logic [31:0] latency;
    logic [31:0] frame_cycles;
    logic [31:0] stall_cycles;
    logic color_accept;
    logic window_clear;
    logic gray; // 1 - greyscale, 0 - RGB
    logic [1:0] combine_mode; //pass, abs, abs_sum, sqrt
    logic invert; //1 - invert output pixel 
    logic [2:0] k1_shift; //rounding shift for k1
    logic [2:0] k2_shift; //rounding shift for k2

    logic signed [4:0] k1_coef [0:8]; //kernal 1 coefficients
    logic signed [4:0] k2_coef [0:8]; //kernal 2 coefficients 
    
     //input gate wires
    logic in_allow;      //from frame_ctrl: state/enable/frame-complete part of the gate
    logic in_skid_ready; //input skid has room
    logic pin_open;      //final gate at the s_axis pin
    //datapath reset: aresetn, plus one cycle of reset after every SOFT_RESET so the
    //whole pipeline and both skid buffers are flushed
    logic dp_rst_nq; 

    assign pipe_en = out_axis_ready; 
    assign color_accept = in_axis_valid && in_axis_ready && (busy || in_axis_start);
    assign window_clear = soft_reset || frame_done;
     
    //dp_rst_nq is a flop output (glitch free). Low during aresetn, and for the cycle after SOFT_RESET.
    always_ff @(posedge aclk or negedge aresetn) begin
        if (!aresetn) dp_rst_nq <= 1'b0;
        else          dp_rst_nq <= ~soft_reset;
    end

    //FIX: block the pin itself. Pixels are only accepted when frame_ctrl allows it, never
    //during a soft-reset flush, and the skid never sees valid when the pin says not ready.
    assign pin_open      = in_allow & ~soft_reset & dp_rst_nq;
    assign s_axis_tready = in_skid_ready & pin_open;

    axis_skid uaxisinput1 (
        .aclk(aclk), .aresetn(dp_rst_nq),
        .s_axis_tdata(s_axis_tdata),
        .s_axis_tuser(s_axis_tuser),
        .s_axis_tlast(s_axis_tlast),
        .s_axis_tvalid(s_axis_tvalid & pin_open),
        .s_axis_tready(in_skid_ready),

        .m_axis_tdata(in_axis_data),
        .m_axis_tuser(in_axis_start),
        .m_axis_tlast(in_axis_eline),
        .m_axis_tvalid(in_axis_valid),
        .m_axis_tready(in_axis_ready)
    );

    color_stage ucolor1(
        .clk_i(aclk), .rst_ni(dp_rst_nq), .pipe_en_i(pipe_en), .gray_i(gray), .clear_i(window_clear),
        .data_i(in_axis_data),
        .valid_i(color_accept),
        .start_i(in_axis_start),
        .eline_i(in_axis_eline),

        .data_o(color_data),
        .valid_o(color_valid),
        .start_o(color_start),
        .eline_o(color_eline)
    );

    line_window uwindow1(
        .clk_i(aclk), .rst_ni(dp_rst_nq), .clear_i(window_clear), .pipe_en_i(pipe_en),
        .in_valid_i(color_valid),
        .pixel_i(color_data),
        .in_ready_o(),

        .window_o(window_data),
        .valid_o(window_valid),
        .sof_o(window_start),
        .eol_o(window_eline),
        .draining_o(),
        .drain_done_o()
    );

    kernel3x3 uker11 (
        .clk_i(aclk), .rst_ni(dp_rst_nq), .pipe_en_i(pipe_en),
        .data_i(window_data),
        .valid_i(window_valid),
        .start_i(window_start),
        .eline_i(window_eline),

        .coef_i(k1_coef), 
        .shift_i(k1_shift),

        .result(k1_data),
        .valid_o(k1_valid),
        .start_o(k1_start),
        .eline_o(k1_eline)
    );

    kernel3x3 uker21 (
        .clk_i(aclk), .rst_ni(dp_rst_nq), .pipe_en_i(pipe_en),
        .data_i(window_data),
        .valid_i(window_valid),
        .start_i(window_start),
        .eline_i(window_eline),

        .coef_i(k2_coef), 
        .shift_i(k2_shift),

        .result(k2_data)
    );

    
    combine ucombine1 (
        .clk_i(aclk), .rst_ni(dp_rst_nq), .pipe_en_i(pipe_en), .mode_i(combine_mode),
        .k1_i(k1_data),
        .k2_i(k2_data),
        .valid_i(k1_valid),
        .start_i(k1_start),
        .eline_i(k1_eline),

        .data_o(combine_data),
        .valid_o(combine_valid),
        .start_o(combine_start),
        .eline_o(combine_eline)
    );

out_stage uoutstage1(
        .clk_i(aclk), .rst_ni(dp_rst_nq), .pipe_en_i(pipe_en), .invert_i(invert),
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
        .aclk(aclk), .aresetn(dp_rst_nq),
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

        .busy(busy),
        .frame_done(frame_done),
        .sof_err(sof_err),
        .eol_err(eol_err),
        .load_active(load_active),
        .frame_count_i(frame_count),
        .latency_i(latency),
        .frame_cycles_i(frame_cycles),
        .stall_cycles_i(stall_cycles),

        .enable(enable),
        .soft_reset(soft_reset),
        .gray(gray),
        .combine_mode(combine_mode),
        .invert(invert),
        .k1_shift(k1_shift),
        .k2_shift(k2_shift),
        .k1_coef(k1_coef), 
        .k2_coef(k2_coef), 
        .irq_o(irq_o) 
    );
    frame_ctrl uframecntrl1 (
       .aclk(aclk), .aresetn(aresetn),
        .enable(enable),
        .soft_reset(soft_reset),
        .pixel_valid(in_axis_valid),
        .frame_start(in_axis_start),
        .line_end(in_axis_eline),
        .pixel_ready(in_axis_ready),


        .pin_valid(s_axis_tvalid),
        .pin_user(s_axis_tuser),
        .pin_ready(s_axis_tready),
        .in_allow(in_allow),

        .pipe_en(pipe_en),
        .out_valid(m_axis_tvalid),
        .out_ready(m_axis_tready),
        .drain(drain),
        .busy(busy),
        .frame_done(frame_done),
        .sof_err(sof_err),
        .eol_err(eol_err),
        .load_active(load_active),
        .frame_count_o(frame_count),
        .latency_o(latency),
        .frame_cycles_o(frame_cycles),
        .stall_cycles_o(stall_cycles)
    );


endmodule 