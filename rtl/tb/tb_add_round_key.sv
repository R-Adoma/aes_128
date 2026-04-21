module tb_add_round_key;

logic [7:0] in_state     [0:3][0:3];
logic [7:0] round_key    [0:3][0:3];
logic [7:0] out_state    [0:3][0:3];
logic [7:0] expected_out [0:3][0:3];

add_round_key dut (
    .in(in_state),
    .round_key(round_key),
    .out(out_state)
);

task automatic load_test_vectors;
    begin
        in_state[0][0] = 8'h04; in_state[0][1] = 8'he0; in_state[0][2] = 8'h48; in_state[0][3] = 8'h28;
        in_state[1][0] = 8'h66; in_state[1][1] = 8'hcb; in_state[1][2] = 8'hf8; in_state[1][3] = 8'h06;
        in_state[2][0] = 8'h81; in_state[2][1] = 8'h19; in_state[2][2] = 8'hd3; in_state[2][3] = 8'h26;
        in_state[3][0] = 8'he5; in_state[3][1] = 8'h9a; in_state[3][2] = 8'h7a; in_state[3][3] = 8'h4c;

        round_key[0][0] = 8'ha0; round_key[0][1] = 8'h88; round_key[0][2] = 8'h23; round_key[0][3] = 8'h2a;
        round_key[1][0] = 8'hfa; round_key[1][1] = 8'h54; round_key[1][2] = 8'ha3; round_key[1][3] = 8'h6c;
        round_key[2][0] = 8'hfe; round_key[2][1] = 8'h2c; round_key[2][2] = 8'h39; round_key[2][3] = 8'h76;
        round_key[3][0] = 8'h17; round_key[3][1] = 8'hb1; round_key[3][2] = 8'h39; round_key[3][3] = 8'h05;

        expected_out[0][0] = 8'ha4; expected_out[0][1] = 8'h68; expected_out[0][2] = 8'h6b; expected_out[0][3] = 8'h02;
        expected_out[1][0] = 8'h9c; expected_out[1][1] = 8'h9f; expected_out[1][2] = 8'h5b; expected_out[1][3] = 8'h6a;
        expected_out[2][0] = 8'h7f; expected_out[2][1] = 8'h35; expected_out[2][2] = 8'hea; expected_out[2][3] = 8'h50;
        expected_out[3][0] = 8'hf2; expected_out[3][1] = 8'h2b; expected_out[3][2] = 8'h43; expected_out[3][3] = 8'h49;
    end
endtask

initial begin
    load_test_vectors();
    #1;

    for (int row = 0; row < 4; row++) begin
        for (int col = 0; col < 4; col++) begin
            if (dut.out[row][col] !== expected_out[row][col]) begin
                $fatal(
                    1,
                    "add_round_key mismatch at row %0d col %0d: got %02h expected %02h",
                    row,
                    col,
                    dut.out[row][col],
                    expected_out[row][col]
                );
            end
        end
    end

    $display("tb_add_round_key: PASS");
    $finish;
end

endmodule
