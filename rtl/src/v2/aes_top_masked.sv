module aes_top_masked #(
    parameter int NUM_ROUNDS    = 10,
    parameter int KEY_W         = 128,
    parameter int ROUND_KEYS_W  = (NUM_ROUNDS + 1) * KEY_W,
    parameter int ROUND_MASKS_W = (NUM_ROUNDS + 1) * KEY_W
) (
    input  logic                  clk,
    input  logic                  rst_n,
    input  logic                  start,
    input  logic [KEY_W-1:0]      plaintext,
    input  logic [KEY_W-1:0]      key,
    input  logic [ROUND_MASKS_W-1:0] round_masks_flat,
    output logic [KEY_W-1:0]      ciphertext,
    output logic                  valid
);

localparam int NUM_ROUND_KEYS = NUM_ROUNDS + 1;
localparam int STATE_DIM      = 4;
localparam int BYTE_W         = 8;

typedef logic [7:0] state_t [0:3][0:3];

state_t key_state;
logic [KEY_W-1:0] state_masked_reg;
logic [KEY_W-1:0] current_mask_reg;
logic [KEY_W-1:0] state_masked_out;
logic [KEY_W-1:0] output_mask;
logic [KEY_W-1:0] current_round_key_vec;
logic [KEY_W-1:0] initial_mask_vec;
logic [KEY_W-1:0] next_subbytes_mask_vec;
logic [ROUND_KEYS_W-1:0] round_keys_flat;
logic [3:0] round_num;
logic       last_round;
logic       key_ready;

function automatic logic [KEY_W-1:0] get_round_word(
    input logic [ROUND_MASKS_W-1:0] packed_bus,
    input logic [3:0]               round_idx
);
    get_round_word = packed_bus[ROUND_MASKS_W - 1 - KEY_W * round_idx -: KEY_W];
endfunction

function automatic logic [KEY_W-1:0] get_round_key(
    input logic [ROUND_KEYS_W-1:0] round_keys_bus,
    input logic [3:0]              round_idx
);
    get_round_key = round_keys_bus[ROUND_KEYS_W - 1 - KEY_W * round_idx -: KEY_W];
endfunction

always @* begin
    initial_mask_vec = get_round_word(round_masks_flat, 4'd0);

    if (round_num <= NUM_ROUNDS) begin
        current_round_key_vec   = get_round_key(round_keys_flat, round_num);
        next_subbytes_mask_vec  = get_round_word(round_masks_flat, round_num);
    end else begin
        current_round_key_vec  = '0;
        next_subbytes_mask_vec = '0;
    end

    for (int col = 0; col < STATE_DIM; col++) begin
        for (int row = 0; row < STATE_DIM; row++) begin
            key_state[row][col] = key[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
        end
    end
end

aes_round_masked u_round_masked(
    .state_masked_in_flat(state_masked_reg),
    .round_key_flat(current_round_key_vec),
    .current_mask_flat(current_mask_reg),
    .next_subbytes_mask_flat(next_subbytes_mask_vec),
    .last_round(last_round),
    .state_masked_out_flat(state_masked_out),
    .output_mask_flat(output_mask)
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
        state_masked_reg <= '0;
        current_mask_reg <= '0;
        ciphertext       <= '0;
    end else if (start) begin
        state_masked_reg <= plaintext ^ key ^ initial_mask_vec;
        current_mask_reg <= initial_mask_vec;
        ciphertext       <= '0;
    end else if ((round_num != 4'd0) && !valid) begin
        state_masked_reg <= state_masked_out;
        current_mask_reg <= output_mask;

        if (last_round) begin
            ciphertext <= state_masked_out ^ output_mask;
        end
    end
end

endmodule
