module tb_aes_round;

logic [127:0] state_in_flat;
logic [127:0] round_key_flat;
logic [127:0] state_out_flat;
logic         last_round;

aes_round dut (
    .state_in_flat(state_in_flat),
    .round_key_flat(round_key_flat),
    .last_round(last_round),
    .state_out_flat(state_out_flat)
);

initial begin
    state_in_flat  = 128'h193de3bea0f4e22b9ac68d2ae9f84808;
    round_key_flat = 128'ha0fafe1788542cb123a339392a6c7605;

    last_round = 1'b0;
    #1;
    if (state_out_flat !== 128'ha49c7ff2689f352b6b5bea43026a5049) begin
        $fatal(1, "aes_round full mismatch: got %032h", state_out_flat);
    end

    last_round = 1'b1;
    #1;
    if (state_out_flat !== 128'h7445a32768e07e1f9be228c8344beee0) begin
        $fatal(1, "aes_round final mismatch: got %032h", state_out_flat);
    end

    $display("tb_aes_round: PASS");
    $finish;
end

endmodule
