module sub_bytes (
    input  logic [7:0] in  [0:3][0:3],
    output logic [7:0] out [0:3][0:3]
);

logic [7:0] sbox [0:255];

initial begin
    $readmemh("rtl/mem/aes_sbox.mem", sbox);

end

genvar i, j;
generate
    for(i = 0; i < 4; i++) begin 
        for(j = 0; j < 4; j++) begin 
            assign out[i][j] = sbox[in[i][j]];
        end
    end
endgenerate
endmodule