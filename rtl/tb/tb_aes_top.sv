module tb_aes_top;

logic         clk        = 1'b0;
logic         rst_n      = 1'b0;
logic         start      = 1'b0;
logic [127:0] plaintext  = 128'h00112233445566778899aabbccddeeff;
logic [127:0] key        = 128'h000102030405060708090a0b0c0d0e0f;
logic [127:0] ciphertext;
logic         valid;

aes_top dut (
    .clk(clk),
    .rst_n(rst_n),
    .start(start),
    .plaintext(plaintext),
    .key(key),
    .ciphertext(ciphertext),
    .valid(valid)
);

always #5 clk = ~clk;

initial begin
    #12;
    rst_n = 1'b1;

    @(negedge clk);
    start = 1'b1;

    @(negedge clk);
    start = 1'b0;

    for (int cycle = 0; cycle < 20; cycle++) begin
        @(posedge clk);
        #1;

        if (valid) begin
            if (ciphertext !== 128'h69c4e0d86a7b0430d8cdb78070b4c55a) begin
                $fatal(1, "aes_top ciphertext mismatch: got %032h", ciphertext);
            end

            $display("tb_aes_top: PASS");
            $finish;
        end
    end

    $fatal(1, "aes_top never asserted valid");
end

endmodule
