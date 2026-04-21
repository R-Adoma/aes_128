module add_round_key (
    input  logic [7:0] in        [0:3][0:3],
    input  logic [7:0] round_key [0:3][0:3],
    output logic [7:0] out       [0:3][0:3]
);

genvar i, j;

generate
    for(i = 0; i < 4; i++) begin 
        for(j = 0; j < 4; j++) begin 
            assign out[i][j] = in[i][j] ^ round_key[i][j];
        end
    end
endgenerate

endmodule 