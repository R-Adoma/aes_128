module aes_top #(
    parameter int NUM_ROUNDS   = 10,
    parameter int KEY_W        = 128,
    parameter int ROUND_KEYS_W = (NUM_ROUNDS + 1) * KEY_W
) (
    input  logic         clk,
    input  logic         rst_n,
    input  logic         start,
    input  logic [KEY_W-1:0] plaintext,
    input  logic [KEY_W-1:0] key,
    output logic [KEY_W-1:0] ciphertext,
    output logic         valid
);

localparam int NUM_ROUND_KEYS = NUM_ROUNDS + 1;
localparam int STATE_DIM      = 4;
localparam int BYTE_W         = 8;

typedef logic [7:0] state_t [0:3][0:3];

state_t key_state;
logic [KEY_W-1:0] state_reg;
logic [KEY_W-1:0] state_out;
logic [KEY_W-1:0] current_round_key_vec;
logic [ROUND_KEYS_W-1:0] round_keys_flat;
logic [3:0] round_num;
logic       last_round;
logic       key_ready;

function automatic logic [KEY_W-1:0] get_round_key(
    input logic [ROUND_KEYS_W-1:0] round_keys_bus,
    input logic [3:0]              round_idx
);
    get_round_key = round_keys_bus[ROUND_KEYS_W - 1 - KEY_W * round_idx -: KEY_W];
endfunction

always @* begin
    if (round_num <= NUM_ROUNDS) current_round_key_vec = get_round_key(round_keys_flat, round_num);
    else                         current_round_key_vec = '0;

    for (int col = 0; col < STATE_DIM; col++) begin
        for (int row = 0; row < STATE_DIM; row++) begin
            key_state[row][col]       = key[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
        end
    end
end

aes_round u_round(
    .state_in_flat(state_reg),
    .round_key_flat(current_round_key_vec),
    .last_round(last_round),
    .state_out_flat(state_out)
);

key_expansion u_key_expansion(
    .clk(clk),
    .rst_n(rst_n),
    .start(start),
    .key(key_state),
    .round_keys_flat(round_keys_flat),
    .ready(key_ready)
);

aes_ctrl u_ctrl(
    .clk(clk),
    .rst_n(rst_n),
    .start(start),
    .round_num(round_num),
    .last_round(last_round),
    .valid(valid)
);

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        state_reg   <= '0;
        ciphertext <= '0;
    end else if (start) begin
        state_reg   <= plaintext ^ key;
        ciphertext <= '0;
    end else if ((round_num != 4'd0) && !valid) begin
        state_reg <= state_out;

        if (last_round) begin
            ciphertext <= state_out;
        end
    end
end

endmodule
