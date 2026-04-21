module tb_sub_bytes;

logic [7:0] in_state  [0:3][0:3];
logic [7:0] out_state [0:3][0:3];
logic [7:0] expected  [0:3][0:3];

sub_bytes dut (
    .in(in_state),
    .out(out_state)
);

task automatic load_test_state;
    begin
        in_state[0][0] = 8'h19; in_state[0][1] = 8'ha0; in_state[0][2] = 8'h9a; in_state[0][3] = 8'he9;
        in_state[1][0] = 8'h3d; in_state[1][1] = 8'hf4; in_state[1][2] = 8'hc6; in_state[1][3] = 8'hf8;
        in_state[2][0] = 8'he3; in_state[2][1] = 8'he2; in_state[2][2] = 8'h8d; in_state[2][3] = 8'h48;
        in_state[3][0] = 8'hbe; in_state[3][1] = 8'h2b; in_state[3][2] = 8'h2a; in_state[3][3] = 8'h08;

        expected[0][0] = 8'hd4; expected[0][1] = 8'he0; expected[0][2] = 8'hb8; expected[0][3] = 8'h1e;
        expected[1][0] = 8'h27; expected[1][1] = 8'hbf; expected[1][2] = 8'hb4; expected[1][3] = 8'h41;
        expected[2][0] = 8'h11; expected[2][1] = 8'h98; expected[2][2] = 8'h5d; expected[2][3] = 8'h52;
        expected[3][0] = 8'hae; expected[3][1] = 8'hf1; expected[3][2] = 8'he5; expected[3][3] = 8'h30;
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
                    "sub_bytes mismatch at row %0d col %0d: got %02h expected %02h",
                    row,
                    col,
                    dut.out[row][col],
                    expected[row][col]
                );
            end
        end
    end

    $display("tb_sub_bytes: PASS");
    $finish;
end

endmodule
