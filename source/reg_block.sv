module reg_block (
input logic aclk,
input logic aresetn,
input logic [7:0] reg_addr,
input logic [31:0] reg_wdata,
input logic reg_we, // one-cycle write 
input logic reg_re, // one-cycle read 
output logic [31:0] reg_rdata,
output logic reg_err, 
output logic irq_o
);

    logic frame_done;
    logic fram_err; 
    logic gray; 
    logic [1:0] combine_mode; 
    logic invert; 
    logic [2:0] k1_shift; 
    logic [2:0] k2_shift; 
    logic signed [4:0] k1_coef [0:8];
    logic signed [4:0] k2_coef [0:8]; 

always_ff @(posedge aclk) begin
    if (!aresetn) begin 
        gray <= '0;
        combine_mode <= '0;
        invert <= '0;
        k1_shift <= '0;
        k2_shift <= '0;
        k1_coef <= '0;
        k2_coef <= '0;
        irq_o <= '0;
    end 
    else begin 
        if (reg_addr) begin
            if (reg_we) begin 
                reg_addr <= reg_wdata;
            end 

            if (reg_re) begin 
                reg_rdata <= reg_addr;
            end 
        end
        else begin 
            reg_err <= '1; 
        end
    end
end 

endmodule