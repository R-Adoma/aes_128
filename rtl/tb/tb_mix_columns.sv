module tb_mix_columns;

logic [7:0] in_state  [0:3][0:3];
logic [7:0] out_state [0:3][0:3];
logic [7:0] expected  [0:3][0:3];

mix_columns dut (
    .in(in_state),
    .out(out_state)
);

task automatic load_test_state;
    begin
        in_state[0][0] = 8'hd4; in_state[0][1] = 8'he0; in_state[0][2] = 8'hb8; in_state[0][3] = 8'h1e;
        in_state[1][0] = 8'hbf; in_state[1][1] = 8'hb4; in_state[1][2] = 8'h41; in_state[1][3] = 8'h27;
        in_state[2][0] = 8'h5d; in_state[2][1] = 8'h52; in_state[2][2] = 8'h11; in_state[2][3] = 8'h98;
        in_state[3][0] = 8'h30; in_state[3][1] = 8'hae; in_state[3][2] = 8'hf1; in_state[3][3] = 8'he5;

        expected[0][0] = 8'h04; expected[0][1] = 8'he0; expected[0][2] = 8'h48; expected[0][3] = 8'h28;
        expected[1][0] = 8'h66; expected[1][1] = 8'hcb; expected[1][2] = 8'hf8; expected[1][3] = 8'h06;
        expected[2][0] = 8'h81; expected[2][1] = 8'h19; expected[2][2] = 8'hd3; expected[2][3] = 8'h26;
        expected[3][0] = 8'he5; expected[3][1] = 8'h9a; expected[3][2] = 8'h7a; expected[3][3] = 8'h4c;
    end
endtask

initial begin
    load_test_state();
    #1;

    for (int row = 0; row < 4; row++) begin
        for (int col = 0; col < 4; col++) begin
            if (dut.out[row][col] !== expected[row][col]) begin
                $fatal(
                    1,
                    "mix_columns mismatch at row %0d col %0d: got %02h expected %02h",
                    row,
                    col,
                    dut.out[row][col],
                    expected[row][col]
                );
            end
        end
    end

    $display("tb_mix_columns: PASS");
    $finish;
end

endmodule
