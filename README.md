# RTL AES Side-Channel Analysis

This project implements an AES-128 encryptor in SystemVerilog, generates simulated
side-channel traces from RTL switching activity, and uses correlation power
analysis (CPA) to recover the secret key from a vulnerable implementation. It
then adds a masked AES variant and shows that the demonstrated first-order CPA
attacks no longer recover the key under the same trace model.

The goal is to explore how hardware implementations can leak information via means like power correlated switching activity.

## Project Structure

```text
rtl/
  mem/
    aes_sbox.mem                  AES S-box lookup table
  src/
    aes_top.sv                    V1 AES-128 top level
    aes_round.sv                  V1 AES round function
    key_expansion.sv              AES-128 key schedule
    aes_ctrl.sv                   Round-control FSM
    v2/
      aes_top_masked.sv           Masked AES top level
      aes_round_masked.sv         Masked round function
  tb/
    tb_*.sv                       V1 self-checking benches
    v2/
      tb_*_masked.sv              V2 self-checking benches and trace bench

scripts/
  generate_traces.py              Runs RTL sims and emits attacker/full datasets
  data_analysis.py                Simple CPA key-recovery script
  plot_attack_results.py          Generates JSON summaries and plots
  run_tests.py                    Runs the self-checking RTL testbenches
```

Generated datasets and plots are ignored by git because they can be large and
are reproducible from the scripts.

## Requirements

- Python 3
- Icarus Verilog (`iverilog` and `vvp`)
- Python packages in `requirements.txt`

Install Python dependencies with:

```bash
python3 -m pip install -r requirements.txt
```

## Verify The RTL

Run all self-checking testbenches:

```bash
python3 scripts/run_tests.py
```

Run only the original or masked suite:

```bash
python3 scripts/run_tests.py --suite v1
python3 scripts/run_tests.py --suite v2
```

## Generate Traces

The trace generator runs one RTL simulation per plaintext, parses the VCD, and
turns selected switching activity into one noisy scalar trace per encryption.
It writes both a full internal dataset and an attacker-facing dataset.

Generate V1 vulnerable traces:

```bash
python3 scripts/generate_traces.py \
  --variant unmasked \
  --num-traces 2000 \
  --sigma 0.75 \
  --sample-period 1 \
  --output scripts/data/aes_trace_dataset_2000_hires.json
```

Generate V2 masked traces:

```bash
python3 scripts/generate_traces.py \
  --variant masked \
  --num-traces 5000 \
  --sigma 0.75 \
  --sample-period 1 \
  --output scripts/data/aes_trace_dataset_5000_masked.json
```

The attacker-facing JSON contains only plaintexts, ciphertexts, and noisy
aggregate traces. It does not expose the key, raw VCD internals, or masks.

## Run CPA

The V1 implementation leaks strongly through the initial AddRoundKey register
load:

```systemverilog
state_reg <= plaintext ^ key;
```

The implementation-matched leakage model is therefore `xor_hw`:

```bash
python3 scripts/data_analysis.py \
  --dataset scripts/data/aes_trace_dataset_2000_hires_attacker.json \
  --model xor_hw \
  --top-k 3
```

The textbook S-box model can also be tested:

```bash
python3 scripts/data_analysis.py \
  --dataset scripts/data/aes_trace_dataset_2000_hires_attacker.json \
  --model sbox_hw \
  --top-k 3
```

## Generate Plots

Generate plot summaries for V1:

```bash
python3 scripts/plot_attack_results.py \
  --attacker-dataset scripts/data/aes_trace_dataset_2000_hires_attacker.json \
  --output-dir scripts/plots \
  --byte-idx 0
```

Generate plot summaries for V2:

```bash
python3 scripts/plot_attack_results.py \
  --attacker-dataset scripts/data/aes_trace_dataset_5000_masked_attacker.json \
  --output-dir scripts/plots_masked_5000 \
  --byte-idx 0 \
  --coarse-attacker-dataset none \
  --trace-counts 50,100,200,500,1000,1500,2000,3000,4000,5000
```

## Result Summary

For the V1 implementation, the `xor_hw` CPA model recovers the full AES-128 key
once enough traces are collected. This works because the design stores
`plaintext ^ key` directly in a register, and that transition contributes to
the aggregate switching trace.

For the V2 implementation, the initial state is masked:

```systemverilog
state_masked_reg <= plaintext ^ key ^ initial_mask_vec;
```

Fresh masks are supplied per trace and are not included in the attacker-facing
dataset. Under the same simulated aggregate trace model, both tested first-order
models (`xor_hw` and `sbox_hw`) fail to recover the key at 5000 traces.

This does not prove the masked implementation is fully side-channel secure.
Higher-order, glitch-aware, or more physically detailed attacks may still be
possible. The V2 result only shows that the demonstrated first-order CPA attack
is defeated under this project’s trace model.
