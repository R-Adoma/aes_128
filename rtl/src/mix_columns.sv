module mix_columns (
    input  logic [7:0] in  [0:3][0:3],
    output logic [7:0] out [0:3][0:3]
);

// [2 3 1 1]   [b0]   [s0]
// [1 2 3 1] × [b1] = [s1]
// [1 1 2 3]   [b2]   [s2]
// [3 1 1 2]   [b3]   [s3]


    //Multiply byte by x in finite field GF(2^8)
    function automatic [7:0] xtime(input [7:0] b);
        return b[7] ? ((b << 1) ^ 8'h1b) : (b << 1);
    endfunction

    genvar j;
    generate
        for (j = 0; j < 4; j++) begin : col
            logic [7:0] b0, b1, b2, b3;

            assign b0 = in[0][j];
            assign b1 = in[1][j];
            assign b2 = in[2][j];
            assign b3 = in[3][j];

            assign out[0][j] = xtime(b0) ^ xtime(b1) ^ b1 ^ b2 ^ b3;
            assign out[1][j] = b0 ^ xtime(b1) ^ xtime(b2) ^ b2 ^ b3;
            assign out[2][j] = b0 ^ b1 ^ xtime(b2) ^ xtime(b3) ^ b3;
            assign out[3][j] = xtime(b0) ^ b0 ^ b1 ^ b2 ^ xtime(b3);
        end
    endgenerate

endmodule 

