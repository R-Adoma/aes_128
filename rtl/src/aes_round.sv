module aes_round #(
    parameter int KEY_W     = 128,
    parameter int STATE_DIM = 4,
    parameter int BYTE_W    = 8
) (
    input  logic [KEY_W-1:0] state_in_flat,
    input  logic [KEY_W-1:0] round_key_flat,
    input  logic             last_round,
    output logic [KEY_W-1:0] state_out_flat
);

typedef logic [7:0] state_t [0:STATE_DIM-1][0:STATE_DIM-1];

logic [7:0] sbox [0:255];
state_t state_in;
state_t round_key;
state_t after_subbytes;
state_t after_shiftrows;
state_t after_mixcols;
state_t state_out;

function automatic logic [7:0] xtime(input logic [7:0] b);
    xtime = b[7] ? ((b << 1) ^ 8'h1b) : (b << 1);
endfunction

initial begin
    $readmemh("rtl/mem/aes_sbox.mem", sbox);
end

always @* begin
    for (int col = 0; col < STATE_DIM; col++) begin
        for (int row = 0; row < STATE_DIM; row++) begin
            state_in[row][col]  = state_in_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
            round_key[row][col] = round_key_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W];
        end
    end

    for (int row = 0; row < STATE_DIM; row++) begin
        for (int col = 0; col < STATE_DIM; col++) begin
            after_subbytes[row][col] = sbox[state_in[row][col]];
        end
    end

    for (int row = 0; row < STATE_DIM; row++) begin
        for (int col = 0; col < STATE_DIM; col++) begin
            after_shiftrows[row][col] = after_subbytes[row][(row + col) % STATE_DIM];
        end
    end

    for (int col = 0; col < STATE_DIM; col++) begin
        after_mixcols[0][col] = xtime(after_shiftrows[0][col]) ^ xtime(after_shiftrows[1][col]) ^
                                after_shiftrows[1][col] ^ after_shiftrows[2][col] ^ after_shiftrows[3][col];
        after_mixcols[1][col] = after_shiftrows[0][col] ^ xtime(after_shiftrows[1][col]) ^
                                xtime(after_shiftrows[2][col]) ^ after_shiftrows[2][col] ^ after_shiftrows[3][col];
        after_mixcols[2][col] = after_shiftrows[0][col] ^ after_shiftrows[1][col] ^
                                xtime(after_shiftrows[2][col]) ^ xtime(after_shiftrows[3][col]) ^
                                after_shiftrows[3][col];
        after_mixcols[3][col] = xtime(after_shiftrows[0][col]) ^ after_shiftrows[0][col] ^
                                after_shiftrows[1][col] ^ after_shiftrows[2][col] ^ xtime(after_shiftrows[3][col]);
    end

    for (int row = 0; row < STATE_DIM; row++) begin
        for (int col = 0; col < STATE_DIM; col++) begin
            state_out[row][col] = (last_round ? after_shiftrows[row][col] : after_mixcols[row][col]) ^
                                  round_key[row][col];
            state_out_flat[KEY_W - 1 - BYTE_W * (STATE_DIM * col + row) -: BYTE_W] = state_out[row][col];
        end
    end
end

endmodule
