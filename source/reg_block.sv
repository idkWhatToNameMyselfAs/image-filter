module reg_block 
import img_proc_regs_pkg::*;
(
input logic aclk,
input logic aresetn,
input logic [7:0] reg_addr,
input logic [31:0] reg_wdata,
input logic reg_we, // one-cycle write 
input logic reg_re, // one-cycle read 
output logic [31:0] reg_rdata,
output logic reg_err, 
output logic irq_o,

input logic busy, //frame being processed
input logic frame_done,
input logic sof_err, //start of frame error
input logic eol_err, //end of line error
input logic load_active, 

input logic [31:0] frame_count_i,
input logic [31:0] latency_i,
input logic [31:0] frame_cycles_i,
input logic [31:0] stall_cycles_i,

output logic enable,
output logic soft_reset, 
output logic gray,
output logic [1:0] combine_mode, 
output logic invert,
output logic [2:0] k1_shift, 
output logic [2:0] k2_shift, 
output logic signed [4:0] k1_coef [0:8],
output logic signed [4:0] k2_coef [0:8] 

);

logic [7:0] addr;
assign addr = {reg_addr[7:2], 2'b00}; //ignore 2 lowest bits 

//pending current registers 
logic curr_enable;
logic curr_soft_reset;
logic curr_frame_done;
logic curr_sof_err;
logic curr_eol_err;
logic [3:1] curr_irq_enable; // store status events that can interrupt
logic  curr_gray;
combine_mode_e curr_combine_mode;
logic curr_invert;
logic [2:0] curr_k1_shift;
logic [2:0] curr_k2_shift;
logic signed [4:0] curr_k1_coef [0:8];
logic signed [4:0] curr_k2_coef [0:8];
logic [31:0] curr_scratch; //general register 

logic curr_gray_act;
combine_mode_e curr_combine_mode_act;
logic curr_invert_act;
logic [2:0] curr_k1_shift_act;
logic [2:0] curr_k2_shift_act;
logic signed [4:0] curr_k1_coef_act [0:8];
logic signed [4:0] curr_k2_coef_act [0:8];

//interrupt 
assign irq_o = |(curr_irq_enable & {curr_eol_err, curr_sof_err, curr_frame_done}); 

assign enable = curr_enable; 
assign soft_reset = curr_soft_reset;
assign gray = curr_gray_act;
assign combine_mode = curr_combine_mode_act;
assign invert = curr_invert_act; 
assign k1_shift = curr_k1_shift_act;
assign k2_shift = curr_k2_shift_act; 
assign k1_coef = curr_k1_coef_act;
assign k2_coef = curr_k2_coef_act; 

always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) begin 
        //reset all registers 
        curr_enable <= 1'b0;
        curr_soft_reset <= 1'b0;
        curr_frame_done <= 1'b0;
        curr_sof_err <= 1'b0;
        curr_eol_err <= 1'b0; 
        curr_irq_enable <= '0;
        curr_gray <= 1'b0;
        curr_combine_mode <= CombinePass;
        curr_invert <= 1'b0;
        curr_k1_shift <= '0;
        curr_k2_shift <= '0;
        curr_scratch <= '0;
        curr_gray_act <=1'b0; 
        curr_combine_mode_act <= CombinePass;
        curr_invert_act <= 1'b0;
        curr_k1_shift_act <= '0;
        curr_k2_shift_act <= '0;
        for (int i = 0; i < 9; i++) begin // reset all filter coefficients
            curr_k1_coef[i]     <= '0;
            curr_k2_coef[i]     <= '0;
            curr_k1_coef_act[i] <= '0;
            curr_k2_coef_act[i] <= '0;
        end
        //set center coefficients to 1 
        curr_k1_coef[4] <= K1Row1Reset[12:8];
        curr_k1_coef_act[4] <= K1Row1Reset[12:8];
        reg_err<= 1'b0;
        reg_rdata<= '0;
    end 
    
    else begin 
        //set default values 
        reg_err<= 1'b0;
        reg_rdata <= '0;
        curr_soft_reset <= 1'b0;
         
        if (load_active) begin //new frame is starting
            //update valules (pending to active) 
            curr_gray_act <= curr_gray;
            curr_combine_mode_act <= curr_combine_mode;
            curr_invert_act <= curr_invert;
            curr_k1_shift_act <= curr_k1_shift;
            curr_k2_shift_act <= curr_k2_shift;
            for (int i = 0; i < 9; i++) begin
                curr_k1_coef_act[i] <= curr_k1_coef[i];
                curr_k2_coef_act[i] <= curr_k2_coef[i];
            end
        end 

            //write enable  
            if (reg_we) begin 
                unique case (addr) 
                    CtrlAddr: begin
                        //store first bits of write data 
                        curr_enable <= reg_wdata[0]; 
                        curr_soft_reset <= reg_wdata[1];
                    end
                    StatusAddr: begin 
                        //clear frame done and sof/eol errors 
                        if(reg_wdata[1]) curr_frame_done <= 1'b0; 
                        if(reg_wdata[2]) curr_sof_err <= 1'b0; 
                        if(reg_wdata[3]) curr_eol_err <= 1'b0;
                    end
                    //store if status can interrupt 
                    IrqEnableAddr: curr_irq_enable <= reg_wdata[3:1]; 
                    //store bit to grayscale setting 
                    ColorAddr: curr_gray <= reg_wdata[0]; 
                    //store combine mode 
                    CombineAddr: begin 
                        curr_combine_mode <= combine_mode_e'(reg_wdata[1:0]);
                        curr_invert <= reg_wdata[4];
                    end
                    //store right shift amount 
                    K1ShiftAddr: curr_k1_shift <= reg_wdata[2:0];
                    //write rows of K1 and K2 matrix 
                    K1Row0Addr: begin 
                        curr_k1_coef[0] <= reg_wdata[4:0];
                        curr_k1_coef[1] <= reg_wdata[12:8];
                        curr_k1_coef[2] <= reg_wdata[20:16];
                    end
                    K1Row1Addr: begin 
                        curr_k1_coef[3] <= reg_wdata[4:0];
                        curr_k1_coef[4] <= reg_wdata[12:8];
                        curr_k1_coef[5] <= reg_wdata[20:16];
                    end
                    K1Row2Addr: begin 
                        curr_k1_coef[6] <= reg_wdata[4:0];
                        curr_k1_coef[7] <= reg_wdata[12:8];
                        curr_k1_coef[8] <= reg_wdata[20:16];
                    end
                    K2ShiftAddr: curr_k2_shift <= reg_wdata[2:0];
                    K2Row0Addr: begin 
                        curr_k2_coef[0] <= reg_wdata[4:0];
                        curr_k2_coef[1] <= reg_wdata[12:8];
                        curr_k2_coef[2] <= reg_wdata[20:16];
                    end
                    K2Row1Addr: begin 
                        curr_k2_coef[3] <= reg_wdata[4:0];
                        curr_k2_coef[4] <= reg_wdata[12:8];
                        curr_k2_coef[5] <= reg_wdata[20:16];
                    end
                    K2Row2Addr: begin 
                        curr_k2_coef[6] <= reg_wdata[4:0];
                        curr_k2_coef[7] <= reg_wdata[12:8];
                        curr_k2_coef[8] <= reg_wdata[20:16];
                    end
                    //store whole data if scratch 
                    ScratchAddr: curr_scratch <= reg_wdata;
                    //flag errors 
                    IdAddr, VersionAddr, FrameCountAddr, LatencyAddr, FrameCyclesAddr, StallCyclesAddr: reg_err <= 1'b1;
                    default: reg_err <= 1'b1;
                endcase 
            end 
    if(reg_re) begin 
        unique case (addr)
            IdAddr: reg_rdata <= IdReset;
            VersionAddr: reg_rdata <= VersionReset;
            CtrlAddr: reg_rdata <= {30'd0, 1'b0, curr_enable};
            StatusAddr: reg_rdata <= {28'd0, curr_eol_err, curr_sof_err, curr_frame_done, busy};
            IrqEnableAddr: reg_rdata <= {28'd0, curr_irq_enable, 1'b0};
            ColorAddr: reg_rdata <= {31'd0, curr_gray};
            CombineAddr: reg_rdata <= {27'd0, curr_invert, 2'b00, curr_combine_mode};
            K1ShiftAddr: reg_rdata <= {29'd0, curr_k1_shift};
            K1Row0Addr: reg_rdata <= {11'd0, curr_k1_coef[2], 3'd0, curr_k1_coef[1], 3'd0, curr_k1_coef[0]};
            K1Row1Addr: reg_rdata <= {11'd0, curr_k1_coef[5], 3'd0, curr_k1_coef[4], 3'd0, curr_k1_coef[3]};
            K1Row2Addr: reg_rdata <= {11'd0, curr_k1_coef[8], 3'd0, curr_k1_coef[7], 3'd0, curr_k1_coef[6]};
            K2ShiftAddr: reg_rdata <= {29'd0, curr_k2_shift};
            K2Row0Addr: reg_rdata <= {11'd0, curr_k2_coef[2], 3'd0, curr_k2_coef[1], 3'd0, curr_k2_coef[0]};
            K2Row1Addr: reg_rdata <= {11'd0, curr_k2_coef[5], 3'd0, curr_k2_coef[4], 3'd0, curr_k2_coef[3]};
            K2Row2Addr: reg_rdata <= {11'd0, curr_k2_coef[8], 3'd0, curr_k2_coef[7], 3'd0, curr_k2_coef[6]};
            FrameCountAddr: reg_rdata <= frame_count_i;
            LatencyAddr: reg_rdata <= latency_i;
            FrameCyclesAddr:reg_rdata <= frame_cycles_i;
            StallCyclesAddr:reg_rdata <= stall_cycles_i;
            ScratchAddr:reg_rdata <= curr_scratch;
            default: reg_err <= 1'b1; 
        endcase 
    end

    if (frame_done) begin 
        curr_frame_done <= 1'b1;
    end 
    if (sof_err) begin 
        curr_sof_err <= 1'b1;
    end 
    if (eol_err) begin 
        curr_eol_err <= 1'b1;
    end 
end 
end 
endmodule