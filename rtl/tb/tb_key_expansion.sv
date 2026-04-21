module tb_key_expansion;

localparam int NUM_ROUNDS   = 10;
localparam int KEY_W        = 128;
localparam int ROUND_KEYS_W = (NUM_ROUNDS + 1) * KEY_W;

logic clk   = 1'b0;
logic rst_n = 1'b0;
logic start = 1'b0;
logic [7:0] key [0:3][0:3];
logic [ROUND_KEYS_W-1:0] round_keys_flat;
logic ready;

key_expansion #(
    .NUM_ROUNDS(NUM_ROUNDS),
    .KEY_W(KEY_W),
    .ROUND_KEYS_W(ROUND_KEYS_W)
) dut (
    .clk(clk),
    .rst_n(rst_n),
    .start(start),
    .key(key),
    .round_keys_flat(round_keys_flat),
    .ready(ready)
);

function automatic logic [KEY_W-1:0] get_round_key(input int round_idx);
    get_round_key = round_keys_flat[ROUND_KEYS_W - 1 - KEY_W * round_idx -: KEY_W];
endfunction

task automatic load_test_key;
    begin
        key[0][0] = 8'h00; key[1][0] = 8'h01; key[2][0] = 8'h02; key[3][0] = 8'h03;
        key[0][1] = 8'h04; key[1][1] = 8'h05; key[2][1] = 8'h06; key[3][1] = 8'h07;
        key[0][2] = 8'h08; key[1][2] = 8'h09; key[2][2] = 8'h0a; key[3][2] = 8'h0b;
        key[0][3] = 8'h0c; key[1][3] = 8'h0d; key[2][3] = 8'h0e; key[3][3] = 8'h0f;
    end
endtask

always #5 clk = ~clk;

initial begin
    load_test_key();

    #12;
    rst_n = 1'b1;

    @(negedge clk);
    start = 1'b1;

    @(negedge clk);
    start = 1'b0;

    @(posedge clk);
    #1;

    if (!ready) begin
        $fatal(1, "key_expansion never asserted ready");
    end

    if (get_round_key(0) !== 128'h000102030405060708090a0b0c0d0e0f) begin
        $fatal(1, "round key 0 mismatch: got %032h", get_round_key(0));
    end

    if (get_round_key(1) !== 128'hd6aa74fdd2af72fadaa678f1d6ab76fe) begin
        $fatal(1, "round key 1 mismatch: got %032h", get_round_key(1));
    end

    if (get_round_key(10) !== 128'h13111d7fe3944a17f307a78b4d2b30c5) begin
        $fatal(1, "round key 10 mismatch: got %032h", get_round_key(10));
    end

    $display("tb_key_expansion: PASS");
    $finish;
end

endmodule
