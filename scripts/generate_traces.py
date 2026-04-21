from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RTL_SRC_DIR = PROJECT_ROOT / "rtl" / "src"
RTL_TB_DIR = PROJECT_ROOT / "rtl" / "tb"
UNMASKED_TRACE_TB = RTL_TB_DIR / "tb_aes_trace.sv"
MASKED_TRACE_TB = RTL_TB_DIR / "v2" / "tb_aes_trace_masked.sv"

DEFAULT_KEY_HEX = "000102030405060708090a0b0c0d0e0f"
DEFAULT_NUM_TRACES = 50
DEFAULT_SIGMA = 0.75
DEFAULT_MAX_CYCLES = 32
DEFAULT_SAMPLE_PERIOD = 1
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "aes_trace_dataset.json"
NUM_ROUND_MASKS = 11
KEY_BYTES = 16


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate noisy aggregate AES leakage traces from VCD waveforms."
    )
    parser.add_argument(
        "--num-traces",
        type=int,
        default=DEFAULT_NUM_TRACES,
        help="Number of encryptions/traces to generate when not using --plaintext-file.",
    )
    parser.add_argument(
        "--plaintext-file",
        type=Path,
        help="Optional text file with one 32-hex-character plaintext per line.",
    )
    parser.add_argument(
        "--variant",
        choices=["unmasked", "masked"],
        default="unmasked",
        help="AES RTL variant to simulate.",
    )
    parser.add_argument(
        "--key",
        default=DEFAULT_KEY_HEX,
        help="Fixed AES-128 key as 32 hex characters.",
    )
    parser.add_argument(
        "--sigma",
        type=float,
        default=DEFAULT_SIGMA,
        help="Standard deviation for additive Gaussian noise.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=1234,
        help="Random seed for plaintext generation and noise.",
    )
    parser.add_argument(
        "--max-cycles",
        type=int,
        default=DEFAULT_MAX_CYCLES,
        help="Maximum number of cycles the trace testbench will wait for valid.",
    )
    parser.add_argument(
        "--sample-period",
        type=int,
        default=DEFAULT_SAMPLE_PERIOD,
        help=(
            "Leakage sample period in simulator time units. "
            "1 captures the finest resolution available in the VCD."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output dataset path. JSON is used in this first version.",
    )
    parser.add_argument(
        "--attacker-output",
        type=Path,
        help="Optional attacker-facing dataset path. Defaults to <output stem>_attacker.json.",
    )
    parser.add_argument(
        "--keep-vcds",
        action="store_true",
        help="Keep per-trace VCD files under the output directory for inspection.",
    )
    return parser.parse_args()


def normalize_hex_128(hex_text: str) -> str:
    cleaned = hex_text.strip().lower().replace("_", "")
    if cleaned.startswith("0x"):
        cleaned = cleaned[2:]
    if len(cleaned) != 32 or any(ch not in "0123456789abcdef" for ch in cleaned):
        raise ValueError(f"Expected 32 hex characters, got: {hex_text!r}")
    return cleaned


def run_command(command: List[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def compile_trace_tb(build_dir: Path, variant: str) -> Path:
    source_files = sorted(RTL_SRC_DIR.glob("*.sv"))
    trace_tb = UNMASKED_TRACE_TB

    if variant == "masked":
        source_files.extend(sorted((RTL_SRC_DIR / "v2").glob("*.sv")))
        trace_tb = MASKED_TRACE_TB
    elif variant != "unmasked":
        raise ValueError(f"Unsupported variant: {variant}")

    output_path = build_dir / "tb_aes_trace.vvp"

    command = [
        "iverilog",
        "-g2012",
        "-o",
        str(output_path),
        *[str(path) for path in source_files],
        str(trace_tb),
    ]
    result = run_command(command, PROJECT_ROOT)
    if result.returncode != 0:
        raise RuntimeError(
            "iverilog compile failed\n"
            f"command: {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )

    return output_path


def load_plaintexts(args: argparse.Namespace, rng: random.Random) -> List[str]:
    if args.plaintext_file:
        plaintexts: List[str] = []
        for raw_line in args.plaintext_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.split("#", 1)[0].strip()
            if not line:
                continue
            plaintexts.append(normalize_hex_128(line))
        if not plaintexts:
            raise ValueError(f"No plaintexts found in {args.plaintext_file}")
        return plaintexts

    plaintexts = []
    for _ in range(args.num_traces):
        plaintext = "".join(f"{rng.getrandbits(8):02x}" for _ in range(16))
        plaintexts.append(plaintext)
    return plaintexts


def random_round_masks_hex(rng: random.Random) -> str:
    return "".join(
        f"{rng.getrandbits(8):02x}"
        for _ in range(NUM_ROUND_MASKS * KEY_BYTES)
    )


def extract_ciphertext(sim_stdout: str) -> str:
    match = re.search(r"CIPHERTEXT=([0-9a-fA-F]{32})", sim_stdout)
    if not match:
        raise RuntimeError(f"Simulation did not print ciphertext.\nstdout:\n{sim_stdout}")
    return match.group(1).lower()


def vcd_value_to_bits(raw_value: str, width: int) -> Optional[str]:
    lowered = raw_value.lower()
    if any(ch in lowered for ch in "xz"):
        return None
    if lowered.startswith("b"):
        bits = lowered[1:]
    else:
        bits = lowered
    return bits.zfill(width)


def hamming_distance(old_bits: Optional[str], new_bits: Optional[str]) -> int:
    if old_bits is None or new_bits is None:
        return 0
    return sum(1 for old_bit, new_bit in zip(old_bits, new_bits) if old_bit != new_bit)


def parse_vcd_trace(vcd_path: Path, sample_period: int) -> Dict[str, object]:
    if sample_period <= 0:
        raise ValueError("sample_period must be positive")

    scope_stack: List[str] = []
    symbol_to_signal: Dict[str, Dict[str, object]] = {}
    current_values: Dict[str, Optional[str]] = {}

    clock_symbol: Optional[str] = None
    start_symbol: Optional[str] = None
    rst_symbol: Optional[str] = None
    valid_symbol: Optional[str] = None
    monitored_symbols: List[str] = []

    in_definitions = True
    collecting_dumpvars = False

    samples: List[int] = []
    current_cycle_index = -1
    start_cycle: Optional[int] = None
    valid_cycle: Optional[int] = None
    start_sample: Optional[int] = None
    valid_sample: Optional[int] = None

    time_started = False
    time_origin = 0
    current_time = 0
    current_sample_toggles = 0

    def current_sample_index() -> Optional[int]:
        if not time_started:
            return None
        return (current_time - time_origin) // sample_period

    def advance_time(new_time: int) -> None:
        nonlocal time_started, time_origin, current_time, current_sample_toggles

        if not time_started:
            time_started = True
            time_origin = new_time
            current_time = new_time
            return

        old_bin = (current_time - time_origin) // sample_period
        new_bin = (new_time - time_origin) // sample_period

        while old_bin < new_bin:
            samples.append(current_sample_toggles)
            current_sample_toggles = 0
            old_bin += 1

        current_time = new_time

    def update_signal(symbol: str, raw_value: str) -> None:
        nonlocal current_sample_toggles
        nonlocal current_cycle_index, start_cycle, valid_cycle
        nonlocal start_sample, valid_sample

        signal_info = symbol_to_signal.get(symbol)
        if signal_info is None:
            return

        new_bits = vcd_value_to_bits(raw_value, int(signal_info["width"]))
        old_bits = current_values.get(symbol)

        if time_started and symbol in monitored_symbols:
            current_sample_toggles += hamming_distance(old_bits, new_bits)

        current_values[symbol] = new_bits

        if symbol == start_symbol and old_bits != "1" and new_bits == "1" and start_sample is None:
            start_sample = current_sample_index()
        if symbol == valid_symbol and old_bits != "1" and new_bits == "1" and valid_sample is None:
            valid_sample = current_sample_index()

        if symbol == clock_symbol and old_bits == "0" and new_bits == "1":
            current_cycle_index += 1

            if start_symbol is not None and current_values.get(start_symbol) == "1" and start_cycle is None:
                start_cycle = current_cycle_index
            if valid_symbol is not None and current_values.get(valid_symbol) == "1" and valid_cycle is None:
                valid_cycle = current_cycle_index

    for raw_line in vcd_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if in_definitions:
            if line.startswith("$scope"):
                tokens = line.split()
                scope_stack.append(tokens[2])
            elif line.startswith("$upscope"):
                if scope_stack:
                    scope_stack.pop()
            elif line.startswith("$var"):
                tokens = line.split()
                width = int(tokens[2])
                symbol = tokens[3]
                name = tokens[4].lstrip("\\")
                full_name = ".".join(scope_stack + [name])
                symbol_to_signal[symbol] = {"name": full_name, "width": width}

                is_top_level_signal = len(scope_stack) == 1

                if is_top_level_signal and name == "clk":
                    clock_symbol = symbol
                elif is_top_level_signal and name == "start":
                    start_symbol = symbol
                elif is_top_level_signal and name == "rst_n":
                    rst_symbol = symbol
                elif is_top_level_signal and name == "valid":
                    valid_symbol = symbol
                else:
                    monitored_symbols.append(symbol)
            elif line.startswith("$enddefinitions"):
                in_definitions = False
            continue

        if line.startswith("$dumpvars"):
            collecting_dumpvars = True
            continue
        if line.startswith("$end") and collecting_dumpvars:
            collecting_dumpvars = False
            continue
        if line.startswith("#"):
            advance_time(int(line[1:]))
            continue

        if line[0] in "01xXzZ":
            update_signal(line[1:], line[0])
        elif line[0] == "b":
            value_text, symbol = line.split(maxsplit=1)
            update_signal(symbol, value_text)

    if time_started:
        samples.append(current_sample_toggles)

    return {
        "trace": samples,
        "start_cycle": start_cycle,
        "valid_cycle": valid_cycle,
        "start_sample": start_sample,
        "valid_sample": valid_sample,
        "sample_period": sample_period,
        "monitored_signals": [symbol_to_signal[symbol]["name"] for symbol in monitored_symbols],
        "markers": {
            "clock": symbol_to_signal[clock_symbol]["name"] if clock_symbol else None,
            "start": symbol_to_signal[start_symbol]["name"] if start_symbol else None,
            "rst_n": symbol_to_signal[rst_symbol]["name"] if rst_symbol else None,
            "valid": symbol_to_signal[valid_symbol]["name"] if valid_symbol else None,
        },
    }


def add_noise(samples: Iterable[int], sigma: float, rng: random.Random) -> List[float]:
    return [float(sample) + rng.gauss(0.0, sigma) for sample in samples]


def run_trace_capture(
    sim_binary: Path,
    plaintext_hex: str,
    key_hex: str,
    vcd_path: Path,
    max_cycles: int,
    round_masks_hex: Optional[str] = None,
) -> str:
    command = [
        "vvp",
        str(sim_binary),
        f"+PT={plaintext_hex}",
        f"+KEY={key_hex}",
        f"+VCD={vcd_path}",
        f"+MAX_CYCLES={max_cycles}",
    ]
    if round_masks_hex is not None:
        command.append(f"+MASKS={round_masks_hex}")

    result = run_command(command, PROJECT_ROOT)
    if result.returncode != 0:
        raise RuntimeError(
            "vvp simulation failed\n"
            f"command: {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
    return extract_ciphertext(result.stdout)


def write_dataset(dataset: Dict[str, object], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(dataset, indent=2), encoding="utf-8")


def build_attacker_dataset(full_dataset: Dict[str, object]) -> Dict[str, object]:
    traces = full_dataset["traces"]
    metadata = full_dataset["metadata"]

    attacker_traces = []
    for trace in traces:
        attacker_traces.append(
            {
                "index": trace["index"],
                "plaintext_hex": trace["plaintext_hex"],
                "ciphertext_hex": trace["ciphertext_hex"],
                "trace": trace["trace"],
            }
        )

    return {
        "metadata": {
            "threat_model": "Chosen-plaintext attacker with one noisy scalar leakage trace per encryption.",
            "num_traces": metadata["num_traces"],
            "trace_length": metadata["trace_length"],
            "sigma": metadata["sigma"],
            "sample_period": metadata["sample_period"],
            "variant": metadata["variant"],
            "known_fields": ["plaintext_hex", "ciphertext_hex", "trace"],
        },
        "traces": attacker_traces,
    }


def main() -> None:
    args = parse_args()

    rng = random.Random(args.seed)
    key_hex = normalize_hex_128(args.key)
    plaintexts = load_plaintexts(args, rng)

    if args.plaintext_file is None:
        args.num_traces = len(plaintexts)

    output_path = args.output.resolve()
    attacker_output_path = (
        args.attacker_output.resolve()
        if args.attacker_output
        else output_path.with_name(f"{output_path.stem}_attacker{output_path.suffix}")
    )

    if args.keep_vcds:
        vcd_dir = output_path.parent / f"{output_path.stem}_vcd"
        vcd_dir.mkdir(parents=True, exist_ok=True)
        temp_dir_ctx = None
        build_dir = output_path.parent / "build"
        build_dir.mkdir(parents=True, exist_ok=True)
    else:
        temp_dir_ctx = tempfile.TemporaryDirectory(prefix="aes_trace_", dir=str(PROJECT_ROOT))
        build_dir = Path(temp_dir_ctx.name)
        vcd_dir = build_dir

    try:
        sim_binary = compile_trace_tb(build_dir, args.variant)

        traces = []
        monitored_signals: Optional[List[str]] = None
        trace_length: Optional[int] = None

        for trace_idx, plaintext_hex in enumerate(plaintexts):
            round_masks_hex = (
                random_round_masks_hex(rng)
                if args.variant == "masked"
                else None
            )
            vcd_path = vcd_dir / f"trace_{trace_idx:04d}.vcd"
            ciphertext_hex = run_trace_capture(
                sim_binary=sim_binary,
                plaintext_hex=plaintext_hex,
                key_hex=key_hex,
                vcd_path=vcd_path,
                max_cycles=args.max_cycles,
                round_masks_hex=round_masks_hex,
            )
            parsed = parse_vcd_trace(vcd_path, args.sample_period)

            raw_trace = list(parsed["trace"])
            noisy_trace = add_noise(raw_trace, args.sigma, rng)

            if monitored_signals is None:
                monitored_signals = list(parsed["monitored_signals"])
                trace_length = len(raw_trace)
            elif len(raw_trace) != trace_length:
                raise RuntimeError(
                    f"Trace {trace_idx} length {len(raw_trace)} does not match earlier trace length {trace_length}"
                )

            traces.append(
                {
                    "index": trace_idx,
                    "plaintext_hex": plaintext_hex,
                    "ciphertext_hex": ciphertext_hex,
                    "raw_trace": raw_trace,
                    "trace": noisy_trace,
                    "start_cycle": parsed["start_cycle"],
                    "valid_cycle": parsed["valid_cycle"],
                    "start_sample": parsed["start_sample"],
                    "valid_sample": parsed["valid_sample"],
                }
            )
            if round_masks_hex is not None:
                traces[-1]["round_masks_hex"] = round_masks_hex

            if not args.keep_vcds and vcd_path.exists():
                vcd_path.unlink()

        dataset = {
            "metadata": {
                "trace_model": (
                    "Aggregate per-sample Hamming-distance toggle count over dumped "
                    f"signals using a sample period of {args.sample_period} simulator "
                    "time units, plus Gaussian noise."
                ),
                "variant": args.variant,
                "key_hex": key_hex,
                "num_traces": len(traces),
                "sigma": args.sigma,
                "seed": args.seed,
                "max_cycles": args.max_cycles,
                "sample_period": args.sample_period,
                "trace_length": trace_length,
                "monitored_signals": monitored_signals or [],
                "trace_tb": str(
                    (MASKED_TRACE_TB if args.variant == "masked" else UNMASKED_TRACE_TB)
                    .relative_to(PROJECT_ROOT)
                ).replace("\\", "/"),
            },
            "traces": traces,
        }

        write_dataset(dataset, output_path)
        write_dataset(build_attacker_dataset(dataset), attacker_output_path)
        print(f"Wrote {len(traces)} traces to {output_path}")
        print(f"Wrote attacker dataset to {attacker_output_path}")
    finally:
        if temp_dir_ctx is not None:
            temp_dir_ctx.cleanup()
        elif not args.keep_vcds:
            shutil.rmtree(build_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
