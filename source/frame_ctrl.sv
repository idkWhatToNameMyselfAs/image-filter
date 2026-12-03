module frame_ctrl (
input logic aclk,
input logic aresetn,

input logic enable,
input logic soft_reset, 

//incoming pizel 
input logic pixel_valid, //valid
input logic frame_start, //user
input logic line_end, //last 
output logic pixel_ready, //ready 

input logic pipe_en, //1 - pipeline stages advance all together 
input logic out_valid, //m_axis_tvalid
input logic out_ready, //m_axis_tready
output logic drain, //can output skid accept new pixel 

//define states 
output logic busy, //frame being processed
output logic frame_done,
(STATUS.FRAME_DONE)
output logic sof_err, //start of frame error
(STATUS.SOFT_ERR)
output logic eol_err, //end of line error
(STATUS.EOL_ERR)
output logic load_active, 

output logic [31:0] frame_count_o;
output logic [31:0] latency_o;
output logic [31:0] frame_cycles_o;
output logic [31:0] stall_cycles_o;
);

 localparam logic [7:0]  LastIndex  = 8'd255;
localparam logic [15:0] LastOutput = 16'hFFFF;  // last pixel has column index 255
// final output transfer has index 65535

//define states 
typedef enum logic [1:0] { 
	Idle, 
	Recieve, 
	Drain,
	Done
} state

//define current and next markers
state curr_state; 
state next_state;

//column positions of next/next input pixel
logic [7:0] curr_pixel;
logic [7:0] next_pixel; 
//row positions of next/next input pixel
logic[7:0] curr_line; 
logic[7:0] next_line; 

//output counters 
logic[15:0] curr_outcnt; 
logic[15:0] next_outcnt; 

//cycles since first input transfer
logic[31:0] curr_cycle; 
logic[31:0] next_cycle; 

//first ouput transfer seen 
logic curr_firout;
logic next_firout;
//store cycle number when first output pixel is transferred 
logic [31:0] latency_live;
logic [31:0] next_latency_live;
//store cycle number when final output pixel is transferred 
logic [31:0] frame_cycles_live;
logic [31:0] next_frame_cycles_live;

//counts cycles when output has data but downstream reciever isnt ready
logic [31:0] stall_live;
logic [31:0] next_stall_live;


//total frame count 
logic [31:0] curr_frame_count;
logic [31:0] next_frame_count;
//measured latency from last completed frame 
logic [31:0] curr_latency;
logic [31:0] next_latency;
//stores total cycle number from last completed frame 
logic [31:0] curr_total_cycles;
logic [31:0] next_total_cycles;
///stores total cycle number when output has data but downstream reciever isnt ready from last completed frame 
logic [31:0] curr_stall;
logic [31:0] next_stall;


 
logic in_transfer, out_transfer, pixel_at_end, line_at_end;
always_comb begin
	//set initial pixel ready based on state 
	pixel_ready = 1'b0; 
	unique case (curr_state)
      Idle:    pixel_ready = enable; 
      Receive: pixel_ready = pipe_en;
      default: pixel_ready = 1'b0;
    endcase
  end

  assign in_transfer = pixel_valid && pixel_ready;//pixel accepted
  assign out_transfer = out_valid && out_ready; //output pixel transferred
 //is current input pixel at boundary
  assign pixel_at_end = (curr_pixel == LastIndex); 
  assign line_at_end = (curr_line == LastIndex);

  assign busy = (state != IDLE);
  assign drain = (state == Drain);
  assign frame_count_o  = curr_frame_count;
  assign latency_o = curr_latency;
  assign frame_cycles_o = curr_frame_cycles;
  assign stall_cycles_o = curr_stall_cycles;

  always_comb begin 
	//update all variables
	next_state = curr_state;
	next_pixel = curr_pixel;
	next_line = curr_line;
	next_outcnt = curr_outcnt;
	next_cycle = curr_cycle;
	next_firout = curr_firout;
	next_latency_live =latency_live;
	next_frame_cycles_live = frame_cycles_live;
	next_stall_live = stall_live;
	next_frame_count = curr_frame_count;
	next_latency = curr_latency;
	next_total_cycles = curr_total_cycles;
	next_stall = curr_stall;
	//set output pulses to false 
	frame_done = 1'b0;
	sof_err =1'b0;
	eol_err = 1'b0;
	load_active = 1'b0;

	//check current state 
	unique case (state)
		Idle: begin 
			//clear tracking info
			next_pixel = '0;
			next_line = '0;
			next_outcnt  = '0;
			next_cycle = '0;
			next_firout = 1'b0;
			next_latency_live = '0;
			next_frame_cycles_live ='0;
			next_stall_live = '0;

			if (in_transfer) begin 
				if(frame_start) begin // if start of a new frame update positions
					load_actve = 1'b1;  
					eol_err = line_end;
					next_pixel = 8'd1;
					next_line = '0;
					next_cycle = 32'd1;
					next_state = Recieve; 
				end 
				else begin 
					sof_err = 1'b1;//report start of frame error
				end 
			end
		end	
		Recieve: begin 
			if (in_transfer) begin 
				//consider errors start frame and end of line 
				sof_err = frame_start; 
				eol_err = (line_end != pixel_at_end);
				if (pixel_at_end) begin 
					//reset column position 
					next_pixel = '0; 
					if (line_at_end) begin //when all rows and columns are recieved 
						next_state = Drain; //move to next state 
					end 
					else begin 
						next_line = curr_line + 8'd1; //add next line & move rows 
					end 
				end 
				else begin //row not finished move to next column 
					next_pixel = curr_pixel + 8'd1;
				end 
			end 
		end 
	Drain: begin 
		if (out_transfer && (next_outcnt == LastOutput)) begin 
		next_state = Done; // move to next state 
		end 
	end 

	Done: begin 
		frame_done = 1'b1; 
		next_frame_count = curr_frame_count + 32'd1;
		next_latency = latency_live; 
		next_frame_cycles = frame_cycles_live;
		next_stall = stall_live; 
		next_state = Idle; 
	end 

		default: state = Idle; 
	endcase 
	
if (curr_state == Recieve || curr_state Drain) begin 
	//increment cycle counter if recieving or draining 
	next_cycle = curr_cycle + 32'd1; 
	//increment stall counter if output has pixel but downstream isn't ready 
	if (out_valid && !out_ready) begin 
		next_stall_live = stall_live + 32'd1; 
	end 

	if (out_transfer) begin 
		//increment output counter 
		next_outcnt = curr_outcnt + 16'd1; 
		if(!curr_firout) begin
			//mark first output as recieved 
			next_firout = 1'b1; 
			// number of cycles from 1st input to output pixel
			next_latency_live = curr_cycle; 
		end
		if (curr_outcnt = LastOutput) begin 
			// number of cycles when final output pixel is transferred 
			next_frame_cycles_live = curr_cycle; 
		end 
	end 
end

	//if soft reset - clear live trackers 
	if (soft_reset) begin 
		next_state = Idle; 
		frame_done = 1'b0; 
		sof_err = 1'b0; 
		eol_err = 1'b0;
		load_actiive = 1'b0; 
		next_frame_count = curr_frame_count; 
		next_latency = curr_latency; 
		next_total_cycles = curr_total_cycles;
		next_stall = curr_stall; 
	end 
end 

	//on each rising clock edge update values 
	always_ff @(posedge aclk or negedge aresetn) begin 
		if (!aresetn) begin 
			//if reset default everything 
			curr_state <= Idle;
      		curr_pixel <= '0;
      		curr_line  <= '0;
      		curr_outcnt <= '0;
      		curr_cycle <= '0;
      		curr_firout <= 1'b0;
      		latency_live <= '0;
      		frame_cycles_live <= '0;
      		stall_live <= '0;
      		curr_frame_count <= '0;
     		curr_latency <= '0;
      		curr_total_cycles <= '0;
      		curr_stall <= '0;
		end 
		else begin 
			//otherwise set next to current values 
			curr_state <= next_state;
      		curr_pixel <= next_pixel;
      		curr_line  <= next_line;
      		curr_outcnt <= next_outcnt;
      		curr_cycle <= next_cycle;
      		curr_firout <= next_firout;
      		latency_live <= next_latency_live;
      		frame_cycles_live <= next_frame_cycles_live;
      		stall_live  <= next_stall_live;
      		curr_frame_count <= next_frame_count;
      		curr_latency  <= next_latency;
      		curr_total_cycles <= next_total_cycles;
      		curr_stall <= next_stall;
		end 
	end 

endmodule 