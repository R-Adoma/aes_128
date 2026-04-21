module aes_round_masked #(
    parameter int KEY_W     = 128,
    parameter int STATE_DIM = 4,
    parameter int BYTE_W    = 8
) (
    input  logic [KEY_W-1:0] state_masked_in_flat,
    input  logic [KEY_W-1:0] round_key_flat,
    input  logic [KEY_W-1:0] current_mask_flat,
    input  logic [KEY_W-1:0] next_subbytes_mask_flat,
    input  logic             last_round,
    output logic [KEY_W-1:0] state_masked_out_flat,
    output logic [KEY_W-1:0] output_mask_flat
);

typedef logic [7:0] state_t [0:STATE_DIM-1][0:STATE_DIM-1];

logic [7:0] sbox [0:255];
state_t state_masked_in;
state_t round_key;
state_t current_mask;
state_t next_subbytes_mask;
state_t after_subbytes_masked;
state_t after_shiftrows_masked;
state_t after_shiftrows_mask;
state_t after_mixcols_masked;
state_t after_mixcols_mask;
state_t state_masked_out;
state_t output_mask;

function automatic logic [7:0] xtime(input logic [7:0] b);
    xtime = b[7] ? ((b << 1) ^ 8'h1b) : (b << 1);
endfunction

initial begin
    $readmemh("rtl/mem/aes_sbox.mem", sbox);
end

always @* begin
    for (int col = 0; col < STATE_DIM; col++) begin
        for (int row = 0; row < STATE_DIM; row++) begin
            state_masked_in[row][col] = state_masked_in_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
            round_key[row][col]       = round_key_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
            current_mask[row][col]    = current_mask_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
            next_subbytes_mask[row][col] = next_subbytes_mask_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
        end
    end

    for (int row = 0; row < STATE_DIM; row++) begin
        for (int col = 0; col < STATE_DIM; col++) begin
            after_subbytes_masked[row][col] =
                sbox[state_masked_in[row][col] ^ current_mask[row][col]] ^
                next_subbytes_mask[row][col];
        end
    end

    for (int row = 0; row < STATE_DIM; row++) begin
        for (int col = 0; col < STATE_DIM; col++) begin
            after_shiftrows_masked[row][col] = after_subbytes_masked[row][(row + col) % STATE_DIM];
            after_shiftrows_mask[row][col]   = next_subbytes_mask[row][(row + col) % STATE_DIM];
        end
    end

    for (int col = 0; col < STATE_DIM; col++) begin
        after_mixcols_masked[0][col] = xtime(after_shiftrows_masked[0][col]) ^ xtime(after_shiftrows_masked[1][col]) ^
                                       after_shiftrows_masked[1][col] ^ after_shiftrows_masked[2][col] ^
                                       after_shiftrows_masked[3][col];
        after_mixcols_masked[1][col] = after_shiftrows_masked[0][col] ^ xtime(after_shiftrows_masked[1][col]) ^
                                       xtime(after_shiftrows_masked[2][col]) ^ after_shiftrows_masked[2][col] ^
                                       after_shiftrows_masked[3][col];
        after_mixcols_masked[2][col] = after_shiftrows_masked[0][col] ^ after_shiftrows_masked[1][col] ^
                                       xtime(after_shiftrows_masked[2][col]) ^ xtime(after_shiftrows_masked[3][col]) ^
                                       after_shiftrows_masked[3][col];
        after_mixcols_masked[3][col] = xtime(after_shiftrows_masked[0][col]) ^ after_shiftrows_masked[0][col] ^
                                       after_shiftrows_masked[1][col] ^ after_shiftrows_masked[2][col] ^
                                       xtime(after_shiftrows_masked[3][col]);

        after_mixcols_mask[0][col] = xtime(after_shiftrows_mask[0][col]) ^ xtime(after_shiftrows_mask[1][col]) ^
                                     after_shiftrows_mask[1][col] ^ after_shiftrows_mask[2][col] ^
                                     after_shiftrows_mask[3][col];
        after_mixcols_mask[1][col] = after_shiftrows_mask[0][col] ^ xtime(after_shiftrows_mask[1][col]) ^
                                     xtime(after_shiftrows_mask[2][col]) ^ after_shiftrows_mask[2][col] ^
                                     after_shiftrows_mask[3][col];
        after_mixcols_mask[2][col] = after_shiftrows_mask[0][col] ^ after_shiftrows_mask[1][col] ^
                                     xtime(after_shiftrows_mask[2][col]) ^ xtime(after_shiftrows_mask[3][col]) ^
                                     after_shiftrows_mask[3][col];
        after_mixcols_mask[3][col] = xtime(after_shiftrows_mask[0][col]) ^ after_shiftrows_mask[0][col] ^
                                     after_shiftrows_mask[1][col] ^ after_shiftrows_mask[2][col] ^
                                     xtime(after_shiftrows_mask[3][col]);
    end

    for (int row = 0; row < STATE_DIM; row++) begin
        for (int col = 0; col < STATE_DIM; col++) begin
            output_mask[row][col] = last_round ? after_shiftrows_mask[row][col] : after_mixcols_mask[row][col];
            state_masked_out[row][col] =
                (last_round ? after_shiftrows_masked[row][col] : after_mixcols_masked[row][col]) ^
                round_key[row][col];

            output_mask_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W] = output_mask[row][col];
            state_masked_out_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W] =
                state_masked_out[row][col];
        end
    end
end

endmodule
