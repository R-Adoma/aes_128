module shift_rows (
    input  logic [7:0] in  [0:3][0:3],
    output logic [7:0] out [0:3][0:3]
);


genvar i, j;
generate
    for(i = 0; i < 4; i++) begin 
        for(j = 0; j < 4; j++) begin 
            assign out[i][j] = in[i][(i + j) % 4];
        end
    end
endgenerate


endmodule