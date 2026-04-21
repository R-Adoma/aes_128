module aes_ctrl (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        start,
    output logic [3:0]  round_num,
    output logic        last_round,
    output logic        valid
);

typedef enum logic [2:0] {IDLE, INIT, ROUND, FINAL, DONE} state_t;
state_t cur_state, next_state;
logic [3:0] round_counter;

// State register
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) cur_state <= IDLE;
    else        cur_state <= next_state;
end

// Round counter
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) round_counter <= 4'd0;
    else if (cur_state == INIT) round_counter <= 4'd1;
    else if (cur_state == ROUND) round_counter <= round_counter + 1;
    else round_counter <= 4'd0;
end

always_comb begin
    next_state = cur_state;

    case(cur_state) 
        IDLE: if (start) next_state = INIT;
        INIT: next_state = ROUND;
        ROUND: begin
            if (round_counter == 4'd9) next_state = FINAL;
            else                       next_state = ROUND;
        end
        FINAL: next_state = DONE;
        DONE: next_state = IDLE;
        default: next_state = IDLE;
    endcase
end

// Output signals
assign round_num = round_counter;
assign last_round = (cur_state == FINAL);
assign valid      = (cur_state == DONE);

endmodule
