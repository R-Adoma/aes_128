module tb_aes_trace_masked;

localparam int NUM_ROUNDS    = 10;
localparam int KEY_W         = 128;
localparam int ROUND_MASKS_W = (NUM_ROUNDS + 1) * KEY_W;

logic                     clk        = 1'b0;
logic                     rst_n      = 1'b0;
logic                     start      = 1'b0;
logic [KEY_W-1:0]         plaintext  = 128'h00112233445566778899aabbccddeeff;
logic [KEY_W-1:0]         key        = 128'h000102030405060708090a0b0c0d0e0f;
logic [ROUND_MASKS_W-1:0] round_masks_flat;
logic [KEY_W-1:0]         ciphertext;
logic                     valid;

string vcd_path;
int    max_cycles = 32;

aes_top_masked dut (
    .clk(clk),
    .rst_n(rst_n),
    .start(start),
    .plaintext(plaintext),
    .key(key),
    .round_masks_flat(round_masks_flat),
    .ciphertext(ciphertext),
    .valid(valid)
);

always #5 clk = ~clk;

initial begin
    round_masks_flat = {
        128'h00112233445566778899aabbccddeeff,
        128'h102132435465768798a9bacbdcedfe0f,
        128'h2031425364758697a8b9cadbecfd0e1f,
        128'h30415263748596a7b8c9daebfc0d1e2f,
        128'h405162738495a6b7c8d9eafb0c1d2e3f,
        128'h5061728394a5b6c7d8e9fa0b1c2d3e4f,
        128'h60718293a4b5c6d7e8f90a1b2c3d4e5f,
        128'h708192a3b4c5d6e7f8091a2b3c4d5e6f,
        128'h8091a2b3c4d5e6f708192a3b4c5d6e7f,
        128'h90a1b2c3d4e5f60718293a4b5c6d7e8f,
        128'ha0b1c2d3e4f5061728394a5b6c7d8e9f
    };

    if (!$value$plusargs("PT=%h", plaintext)) begin
        plaintext = 128'h00112233445566778899aabbccddeeff;
    end

    if (!$value$plusargs("KEY=%h", key)) begin
        key = 128'h000102030405060708090a0b0c0d0e0f;
    end

    if (!$value$plusargs("MASKS=%h", round_masks_flat)) begin
    end

    if (!$value$plusargs("VCD=%s", vcd_path)) begin
        vcd_path = "aes_trace_masked.vcd";
    end

    if (!$value$plusargs("MAX_CYCLES=%d", max_cycles)) begin
        max_cycles = 32;
    end

    $dumpfile(vcd_path);
    $dumpvars(0, tb_aes_trace_masked.clk);
    $dumpvars(0, tb_aes_trace_masked.rst_n);
    $dumpvars(0, tb_aes_trace_masked.start);
    $dumpvars(0, tb_aes_trace_masked.valid);
    $dumpvars(0, tb_aes_trace_masked.dut.state_masked_reg);
    $dumpvars(0, tb_aes_trace_masked.dut.current_mask_reg);
    $dumpvars(0, tb_aes_trace_masked.dut.ciphertext);
    $dumpvars(0, tb_aes_trace_masked.dut.u_ctrl.cur_state);
    $dumpvars(0, tb_aes_trace_masked.dut.u_ctrl.round_counter);
    $dumpvars(0, tb_aes_trace_masked.dut.u_key_expansion.round_keys_flat);
    $dumpvars(0, tb_aes_trace_masked.dut.u_key_expansion.ready);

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

    $fatal(1, "tb_aes_trace_masked never observed valid within %0d cycles", max_cycles);
end

endmodule
