from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RTL_SRC = PROJECT_ROOT / "rtl" / "src"
RTL_TB = PROJECT_ROOT / "rtl" / "tb"

V1_TESTS = [
    RTL_TB / "tb_key_expansion.sv",
    RTL_TB / "tb_mix_columns.sv",
    RTL_TB / "tb_sub_bytes.sv",
    RTL_TB / "tb_shift_rows.sv",
    RTL_TB / "tb_add_round_key.sv",
    RTL_TB / "tb_aes_round.sv",
    RTL_TB / "tb_aes_ctrl.sv",
    RTL_TB / "tb_aes_top.sv",
]

V2_TESTS = [
    RTL_TB / "v2" / "tb_aes_round_masked.sv",
    RTL_TB / "v2" / "tb_aes_top_masked.sv",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run AES RTL self-checking testbenches.")
    parser.add_argument(
        "--suite",
        choices=["all", "v1", "v2"],
        default="all",
        help="Which test suite to run.",
    )
    return parser.parse_args()


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def compile_and_run(testbench: Path, build_dir: Path, include_v2: bool) -> None:
    output = build_dir / f"{testbench.stem}.vvp"
    sources = sorted(RTL_SRC.glob("*.sv"))
    if include_v2:
        sources.extend(sorted((RTL_SRC / "v2").glob("*.sv")))

    compile_cmd = [
        "iverilog",
        "-g2012",
        "-o",
        str(output),
        *[str(source) for source in sources],
        str(testbench),
    ]
    compile_result = run_command(compile_cmd)
    if compile_result.returncode != 0:
        raise RuntimeError(
            f"Compile failed for {testbench}\n"
            f"stdout:\n{compile_result.stdout}\n"
            f"stderr:\n{compile_result.stderr}"
        )

    run_result = run_command(["vvp", str(output)])
    if run_result.returncode != 0:
        raise RuntimeError(
            f"Simulation failed for {testbench}\n"
            f"stdout:\n{run_result.stdout}\n"
            f"stderr:\n{run_result.stderr}"
        )

    print(run_result.stdout.strip())


def main() -> None:
    args = parse_args()

    selected_tests: list[tuple[Path, bool]] = []
    if args.suite in {"all", "v1"}:
        selected_tests.extend((test, False) for test in V1_TESTS)
    if args.suite in {"all", "v2"}:
        selected_tests.extend((test, True) for test in V2_TESTS)

    with tempfile.TemporaryDirectory(prefix="side_channel_tests_", dir=PROJECT_ROOT) as temp_dir:
        build_dir = Path(temp_dir)
        for testbench, include_v2 in selected_tests:
            compile_and_run(testbench, build_dir, include_v2)

    print(f"PASS: ran {len(selected_tests)} testbenches")


if __name__ == "__main__":
    main()
