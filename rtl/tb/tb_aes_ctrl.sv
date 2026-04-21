module tb_aes_ctrl;

logic       clk   = 1'b0;
logic       rst_n = 1'b0;
logic       start = 1'b0;
logic [3:0] round_num;
logic       last_round;
logic       valid;

aes_ctrl dut (
    .clk(clk),
    .rst_n(rst_n),
    .start(start),
    .round_num(round_num),
    .last_round(last_round),
    .valid(valid)
);

task automatic check_outputs(
    input logic [3:0] expected_round_num,
    input logic       expected_last_round,
    input logic       expected_valid,
    input [255:0]     label
);
    begin
        if (round_num !== expected_round_num) begin
            $fatal(1, "%0s round_num mismatch: got %0d expected %0d", label, round_num, expected_round_num);
        end

        if (last_round !== expected_last_round) begin
            $fatal(1, "%0s last_round mismatch: got %0b expected %0b", label, last_round, expected_last_round);
        end

        if (valid !== expected_valid) begin
            $fatal(1, "%0s valid mismatch: got %0b expected %0b", label, valid, expected_valid);
        end
    end
endtask

always #5 clk = ~clk;

initial begin
    #12;
    rst_n = 1'b1;

    @(negedge clk);
    start = 1'b1;

    @(posedge clk);
    #1;
    check_outputs(4'd0, 1'b0, 1'b0, "init");

    @(negedge clk);
    start = 1'b0;

    for (int round = 1; round <= 9; round++) begin
        @(posedge clk);
        #1;
        check_outputs(round[3:0], 1'b0, 1'b0, "round");
    end

    @(posedge clk);
    #1;
    check_outputs(4'd10, 1'b1, 1'b0, "final");

    @(posedge clk);
    #1;
    check_outputs(4'd0, 1'b0, 1'b1, "done");

    $display("tb_aes_ctrl: PASS");
    $finish;
end

endmodule
