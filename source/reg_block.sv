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

assign irq_o = frame_err; //interrupt if frame has an error 

always_ff @(posedge aclk) begin
    if (!aresetn) begin 
        gray <= '0;
        combine_mode <= '0;
        invert <= '0;
        k1_shift <= '0;
        k2_shift <= '0;
        k1_coef <= '0;//not right syntax 
        k2_coef <= '0;
        irq_o <= '0;
        frame_done<= '0;
        fram_err<= '0;
        reg_err<= '0;
        reg_rdata<= '0;
    end 
    
    else begin 
        reg_err<= '0;
         
        if (reg_addr == valid) begin // not valid syntax check if address is valid
            //define writing to an address
            if (reg_we) begin 
                    gray <= reg_wdata[0]; // check addresses and order 
                    combine_mode <= reg_wdata[2:1];
                    invert <= reg_wdata[3];
                    k1_shift <= reg_wdata[6:4];
                    k2_shift <= reg_wdata[9:7]; //consider k coefficients too
            end 

            //define reading to rdata  
            if (reg_re) begin 
                reg_rdata[0] <=  gray;
                reg_rdata[2:1] <= combine_mode;
                reg_rdata[3] <= invert;
                reg_rdata[6:4] <= k1_shift;
                reg_rdata[9:7] <= k2_shift; //consider k coefficients too
            end 
        end
        else begin //give error if address not valid 
            reg_err <= '1; 
        end
    end
end 



endmodule