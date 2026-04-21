module tb_aes_trace;

logic         clk        = 1'b0;
logic         rst_n      = 1'b0;
logic         start      = 1'b0;
logic [127:0] plaintext  = 128'h00112233445566778899aabbccddeeff;
logic [127:0] key        = 128'h000102030405060708090a0b0c0d0e0f;
logic [127:0] ciphertext;
logic         valid;

string vcd_path;
int    max_cycles = 32;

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
    if (!$value$plusargs("PT=%h", plaintext)) begin
        plaintext = 128'h00112233445566778899aabbccddeeff;
    end

    if (!$value$plusargs("KEY=%h", key)) begin
        key = 128'h000102030405060708090a0b0c0d0e0f;
    end

    if (!$value$plusargs("VCD=%s", vcd_path)) begin
        vcd_path = "aes_trace.vcd";
    end

    if (!$value$plusargs("MAX_CYCLES=%d", max_cycles)) begin
        max_cycles = 32;
    end

    $dumpfile(vcd_path);
    $dumpvars(0, tb_aes_trace.clk);
    $dumpvars(0, tb_aes_trace.rst_n);
    $dumpvars(0, tb_aes_trace.start);
    $dumpvars(0, tb_aes_trace.valid);
    $dumpvars(0, tb_aes_trace.dut.state_reg);
    $dumpvars(0, tb_aes_trace.dut.ciphertext);
    $dumpvars(0, tb_aes_trace.dut.u_ctrl.cur_state);
    $dumpvars(0, tb_aes_trace.dut.u_ctrl.round_counter);
    $dumpvars(0, tb_aes_trace.dut.u_key_expansion.round_keys_flat);
    $dumpvars(0, tb_aes_trace.dut.u_key_expansion.ready);

    #12;
    rst_n = 1'b1;

    @(negedge clk);
    start = 1'b1;

    @(negedge clk);
    start = 1'b0;

    for (int cycle = 0; cycle < max_cycles; cycle++) begin
        @(posedge clk);
        #1;

        if (valid) begin
            $display("CIPHERTEXT=%032h", ciphertext);
            $finish;
        end
    end

    $fatal(1, "tb_aes_trace never observed valid within %0d cycles", max_cycles);
end

endmodule
