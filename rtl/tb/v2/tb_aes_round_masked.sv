module tb_aes_round_masked;

logic [127:0] state_real;
logic [127:0] round_key;
logic [127:0] current_mask;
logic [127:0] next_subbytes_mask;
logic [127:0] state_masked_in;
logic [127:0] state_ref_out;
logic [127:0] state_masked_out;
logic [127:0] output_mask;
logic         last_round;

aes_round u_ref_round (
    .state_in_flat(state_real),
    .round_key_flat(round_key),
    .last_round(last_round),
    .state_out_flat(state_ref_out)
);

aes_round_masked u_masked_round (
    .state_masked_in_flat(state_masked_in),
    .round_key_flat(round_key),
    .current_mask_flat(current_mask),
    .next_subbytes_mask_flat(next_subbytes_mask),
    .last_round(last_round),
    .state_masked_out_flat(state_masked_out),
    .output_mask_flat(output_mask)
);

task automatic check_round(input logic is_last_round);
    begin
        last_round = is_last_round;
        state_masked_in = state_real ^ current_mask;
        #1;

        if ((state_masked_out ^ output_mask) !== state_ref_out) begin
            $fatal(
                1,
                "masked round mismatch last_round=%0b: got %032h expected %032h",
                is_last_round,
                state_masked_out ^ output_mask,
                state_ref_out
            );
        end
    end
endtask

initial begin
    state_real         = 128'h00102030405060708090a0b0c0d0e0f0;
    round_key          = 128'hd6aa74fdd2af72fadaa678f1d6ab76fe;
    current_mask       = 128'hf00102030405060708090a0b0c0d0e0f;
    next_subbytes_mask = 128'h112233445566778899aabbccddeeff00;

    check_round(1'b0);
    check_round(1'b1);

    $display("tb_aes_round_masked: PASS");
    $finish;
end

endmodule
