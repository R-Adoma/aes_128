module key_expansion #(
    parameter int NUM_ROUNDS   = 10,
    parameter int KEY_W        = 128,
    parameter int ROUND_KEYS_W = (NUM_ROUNDS + 1) * KEY_W
) (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       start,
    input  logic [7:0] key [0:3][0:3],
    output logic [ROUND_KEYS_W-1:0] round_keys_flat,
    output logic       ready
);

localparam int NUM_ROUND_KEYS     = NUM_ROUNDS + 1;
localparam int WORD_W             = 32;
localparam int WORDS_PER_ROUNDKEY = KEY_W / WORD_W;
localparam int NUM_EXPANDED_WORDS = NUM_ROUND_KEYS * WORDS_PER_ROUNDKEY;
localparam int STATE_DIM          = 4;

logic [7:0]  sbox [0:255];
logic [WORD_W-1:0] expanded_words [0:NUM_EXPANDED_WORDS-1];

function automatic logic [31:0] rot_word(input logic [31:0] word_in);
    rot_word = {word_in[23:0], word_in[31:24]};
endfunction

function automatic logic [31:0] sub_word(input logic [31:0] word_in);
    sub_word = {
        sbox[word_in[31:24]],
        sbox[word_in[23:16]],
        sbox[word_in[15:8]],
        sbox[word_in[7:0]]
    };
endfunction

function automatic logic [31:0] rcon(input logic [3:0] round_idx);
    case (round_idx)
        4'd1:    rcon = 32'h0100_0000;
        4'd2:    rcon = 32'h0200_0000;
        4'd3:    rcon = 32'h0400_0000;
        4'd4:    rcon = 32'h0800_0000;
        4'd5:    rcon = 32'h1000_0000;
        4'd6:    rcon = 32'h2000_0000;
        4'd7:    rcon = 32'h4000_0000;
        4'd8:    rcon = 32'h8000_0000;
        4'd9:    rcon = 32'h1b00_0000;
        4'd10:   rcon = 32'h3600_0000;
        default: rcon = 32'h0000_0000;
    endcase
endfunction

function automatic int round_key_msb(input int round_idx);
    round_key_msb = ROUND_KEYS_W - 1 - KEY_W * round_idx;
endfunction

function automatic logic [KEY_W-1:0] pack_round_key(input int round_idx);
    pack_round_key = {
        expanded_words[WORDS_PER_ROUNDKEY * round_idx],
        expanded_words[WORDS_PER_ROUNDKEY * round_idx + 1],
        expanded_words[WORDS_PER_ROUNDKEY * round_idx + 2],
        expanded_words[WORDS_PER_ROUNDKEY * round_idx + 3]
    };
endfunction

initial begin
    $readmemh("rtl/mem/aes_sbox.mem", sbox);
end

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        ready <= 1'b0;

        for (int word_idx = 0; word_idx < NUM_EXPANDED_WORDS; word_idx++) begin
            expanded_words[word_idx] = '0;
        end

        for (int round = 0; round < NUM_ROUND_KEYS; round++) begin
            round_keys_flat[round_key_msb(round) -: KEY_W] <= '0;
        end
    end else if (start) begin
        ready <= 1'b1;

        for (int col = 0; col < STATE_DIM; col++) begin
            expanded_words[col] = {key[0][col], key[1][col], key[2][col], key[3][col]};
        end

        for (int word_idx = WORDS_PER_ROUNDKEY; word_idx < NUM_EXPANDED_WORDS; word_idx++) begin
            if ((word_idx % WORDS_PER_ROUNDKEY) == 0) begin
                expanded_words[word_idx] = expanded_words[word_idx - 4] ^
                                           sub_word(rot_word(expanded_words[word_idx - 1])) ^
                                           rcon(word_idx / WORDS_PER_ROUNDKEY);
            end else begin
                expanded_words[word_idx] = expanded_words[word_idx - 4] ^
                                           expanded_words[word_idx - 1];
            end
        end

        for (int round = 0; round < NUM_ROUND_KEYS; round++) begin
            round_keys_flat[round_key_msb(round) -: KEY_W] <= pack_round_key(round);
        end
    end
end

endmodule
