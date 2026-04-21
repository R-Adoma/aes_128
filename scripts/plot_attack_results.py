import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from data_analysis import AES_SBOX


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_ATTACKER_DATASET = SCRIPT_DIR / "data" / "aes_trace_dataset_2000_hires_attacker.json"
DEFAULT_OUTPUT_DIR = SCRIPT_DIR / "plots"
DEFAULT_TRACE_COUNTS = [50, 100, 200, 500, 1000, 1500, 2000]
DEFAULT_MODELS = ["xor_hw", "sbox_hw"]


HW_TABLE = np.array([value.bit_count() for value in range(256)], dtype=np.float64)
SBOX_TABLE = np.array(AES_SBOX, dtype=np.uint8)
GUESS_BYTES = np.arange(256, dtype=np.uint8)[:, None]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate CPA experiment summaries and plots from AES attacker traces."
    )
    parser.add_argument(
        "--attacker-dataset",
        type=Path,
        default=DEFAULT_ATTACKER_DATASET,
        help="Attacker-facing dataset JSON.",
    )
    parser.add_argument(
        "--full-dataset",
        type=Path,
        help="Full dataset JSON containing metadata.key_hex. Defaults to attacker path without _attacker.",
    )
    parser.add_argument(
        "--coarse-attacker-dataset",
        type=Path,
        default=SCRIPT_DIR / "data" / "aes_trace_dataset_2000_attacker.json",
        help=(
            "Optional coarse-resolution attacker dataset for comparison. "
            "Use --coarse-attacker-dataset none to disable."
        ),
    )
    parser.add_argument(
        "--true-key",
        help="Known key as 32 hex characters. Overrides --full-dataset metadata.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for generated JSON summaries and PNG plots.",
    )
    parser.add_argument(
        "--trace-counts",
        default=",".join(str(count) for count in DEFAULT_TRACE_COUNTS),
        help="Comma-separated trace counts for the accuracy-vs-N plot.",
    )
    parser.add_argument(
        "--models",
        default=",".join(DEFAULT_MODELS),
        help="Comma-separated models to compare: xor_hw,sbox_hw.",
    )
    parser.add_argument(
        "--byte-idx",
        type=int,
        default=0,
        help="AES key byte index to use for key-guess and time-correlation plots.",
    )
    parser.add_argument(
        "--absolute-correlation",
        action="store_true",
        help="Rank guesses by absolute correlation magnitude instead of signed correlation.",
    )
    return parser.parse_args()


def parse_csv_ints(text: str) -> list[int]:
    values = []
    for raw_part in text.split(","):
        part = raw_part.strip()
        if part:
            values.append(int(part))
    if not values:
        raise ValueError("Expected at least one integer")
    return values


def parse_csv_models(text: str) -> list[str]:
    models = [part.strip() for part in text.split(",") if part.strip()]
    unsupported = [model for model in models if model not in {"xor_hw", "sbox_hw"}]
    if unsupported:
        raise ValueError(f"Unsupported models: {unsupported}")
    return models


def resolve_optional_dataset(path: Path | None) -> Path | None:
    if path is None:
        return None
    if str(path).lower() == "none":
        return None
    return path.resolve()


def infer_full_dataset_path(attacker_path: Path) -> Path:
    name = attacker_path.name
    if name.endswith("_attacker.json"):
        return attacker_path.with_name(name.replace("_attacker.json", ".json"))
    return attacker_path


def load_true_key(args: argparse.Namespace, attacker_dataset: Path) -> bytes:
    if args.true_key:
        return bytes.fromhex(args.true_key)

    full_dataset_path = args.full_dataset or infer_full_dataset_path(attacker_dataset)
    with full_dataset_path.open("r", encoding="utf-8") as handle:
        full_dataset = json.load(handle)

    return bytes.fromhex(full_dataset["metadata"]["key_hex"])


def load_attacker_dataset(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    plaintexts = np.array(
        [list(bytes.fromhex(entry["plaintext_hex"])) for entry in data["traces"]],
        dtype=np.uint8,
    )
    traces = np.array([entry["trace"] for entry in data["traces"]], dtype=np.float64)

    return data["metadata"], plaintexts, traces


def build_model_matrix(plaintext_byte_column: np.ndarray, model_name: str) -> np.ndarray:
    intermediate = np.bitwise_xor(plaintext_byte_column[None, :], GUESS_BYTES)

    if model_name == "xor_hw":
        return HW_TABLE[intermediate]
    if model_name == "sbox_hw":
        return HW_TABLE[SBOX_TABLE[intermediate]]

    raise ValueError(f"Unsupported model: {model_name}")


def correlation_matrix(model_matrix: np.ndarray, trace_matrix: np.ndarray) -> np.ndarray:
    model_centered = model_matrix - model_matrix.mean(axis=1, keepdims=True)
    traces_centered = trace_matrix - trace_matrix.mean(axis=0, keepdims=True)

    numerator = model_centered @ traces_centered
    model_energy = np.sum(model_centered * model_centered, axis=1, keepdims=True)
    trace_energy = np.sum(traces_centered * traces_centered, axis=0, keepdims=True)
    denominator = np.sqrt(model_energy @ trace_energy)

    return np.divide(
        numerator,
        denominator,
        out=np.zeros_like(numerator, dtype=np.float64),
        where=denominator != 0.0,
    )


def rank_byte_guesses(
    plaintexts: np.ndarray,
    traces: np.ndarray,
    byte_idx: int,
    model_name: str,
    use_absolute: bool,
):
    model = build_model_matrix(plaintexts[:, byte_idx], model_name)
    correlations = correlation_matrix(model, traces)
    scoring = np.abs(correlations) if use_absolute else correlations

    best_sample_by_guess = np.argmax(scoring, axis=1)
    best_score_by_guess = scoring[np.arange(256), best_sample_by_guess]
    raw_score_by_guess = correlations[np.arange(256), best_sample_by_guess]
    order = np.argsort(best_score_by_guess)[::-1]

    rankings = []
    for guess in order:
        rankings.append(
            {
                "guess": int(guess),
                "score": float(best_score_by_guess[guess]),
                "raw_score": float(raw_score_by_guess[guess]),
                "sample_idx": int(best_sample_by_guess[guess]),
            }
        )

    return rankings, correlations


def recover_key(
    plaintexts: np.ndarray,
    traces: np.ndarray,
    model_name: str,
    true_key: bytes,
    use_absolute: bool,
):
    byte_results = []
    recovered = []

    for byte_idx in range(16):
        rankings, _ = rank_byte_guesses(
            plaintexts,
            traces,
            byte_idx,
            model_name,
            use_absolute,
        )
        best = rankings[0]
        recovered.append(best["guess"])
        true_guess_rank = next(
            rank for rank, entry in enumerate(rankings, start=1) if entry["guess"] == true_key[byte_idx]
        )
        byte_results.append(
            {
                "byte_idx": byte_idx,
                "true_byte": true_key[byte_idx],
                "best": best,
                "true_guess_rank": true_guess_rank,
                "correct": best["guess"] == true_key[byte_idx],
                "top_guesses": rankings[:5],
            }
        )

    recovered_key = bytes(recovered)
    return {
        "model": model_name,
        "recovered_key": recovered_key.hex(),
        "correct_bytes": sum(result["correct"] for result in byte_results),
        "full_key_correct": recovered_key == true_key,
        "byte_results": byte_results,
    }


def accuracy_vs_trace_count(
    plaintexts: np.ndarray,
    traces: np.ndarray,
    true_key: bytes,
    models: list[str],
    trace_counts: list[int],
    use_absolute: bool,
):
    max_traces = len(plaintexts)
    usable_counts = [count for count in trace_counts if count <= max_traces]
    if max_traces not in usable_counts:
        usable_counts.append(max_traces)
    usable_counts = sorted(set(usable_counts))

    series = {}
    for model_name in models:
        model_points = []
        for count in usable_counts:
            result = recover_key(
                plaintexts[:count],
                traces[:count],
                model_name,
                true_key,
                use_absolute,
            )
            model_points.append(
                {
                    "num_traces": count,
                    "correct_bytes": result["correct_bytes"],
                    "full_key_correct": result["full_key_correct"],
                    "recovered_key": result["recovered_key"],
                }
            )
        series[model_name] = model_points

    return usable_counts, series


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def plot_accuracy_vs_traces(path: Path, accuracy_series: dict) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.8))

    for model_name, points in accuracy_series.items():
        ax.plot(
            [point["num_traces"] for point in points],
            [point["correct_bytes"] for point in points],
            marker="o",
            linewidth=2,
            label=model_name,
        )

    ax.axhline(16, color="0.25", linestyle="--", linewidth=1, label="full key")
    ax.set_title("Key Recovery Accuracy vs Number of Traces")
    ax.set_xlabel("Number of traces")
    ax.set_ylabel("Correct key bytes recovered")
    ax.set_ylim(-0.5, 16.5)
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def plot_guess_scores(path: Path, guess_score_data: dict, true_byte: int) -> None:
    models = list(guess_score_data.keys())
    fig, axes = plt.subplots(len(models), 1, figsize=(9, 3.5 * len(models)), sharex=True)
    if len(models) == 1:
        axes = [axes]

    for ax, model_name in zip(axes, models):
        scores = guess_score_data[model_name]["best_raw_scores"]
        ax.plot(range(256), scores, linewidth=1.6)
        ax.axvline(true_byte, color="tab:red", linestyle="--", label=f"true byte 0x{true_byte:02x}")
        ax.set_title(f"Best Signed Correlation by Key Guess ({model_name})")
        ax.set_ylabel("Correlation")
        ax.grid(True, alpha=0.3)
        ax.legend()

    axes[-1].set_xlabel("Key byte guess")
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def plot_time_correlation(path: Path, time_data: dict) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x_values = list(range(len(time_data["correct_guess"]["correlations"])))

    for label_key, label in [
        ("correct_guess", "correct guess"),
        ("best_wrong_guess", "best wrong guess"),
        ("complement_guess", "bitwise complement"),
    ]:
        if label_key in time_data:
            ax.plot(
                x_values,
                time_data[label_key]["correlations"],
                linewidth=2 if label_key == "correct_guess" else 1.4,
                label=f"{label} 0x{time_data[label_key]['guess']:02x}",
            )

    ax.set_title(f"Correlation Over Time for Key Byte {time_data['byte_idx']}")
    ax.set_xlabel("Trace sample index")
    ax.set_ylabel("Signed correlation")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def plot_model_comparison(path: Path, model_comparison: list[dict]) -> None:
    labels = [f"{entry['dataset_label']}\n{entry['model']}" for entry in model_comparison]
    values = [entry["correct_bytes"] for entry in model_comparison]

    fig, ax = plt.subplots(figsize=(max(7, 1.1 * len(labels)), 4.8))
    bars = ax.bar(labels, values)
    ax.axhline(16, color="0.25", linestyle="--", linewidth=1)
    ax.set_title("Model and Trace-Resolution Comparison")
    ax.set_ylabel("Correct key bytes recovered")
    ax.set_ylim(0, 16.8)
    ax.grid(True, axis="y", alpha=0.3)

    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.25, str(value), ha="center")

    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def plot_resolution_accuracy(path: Path, resolution_series: dict) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.8))

    for label, points in resolution_series.items():
        ax.plot(
            [point["num_traces"] for point in points],
            [point["correct_bytes"] for point in points],
            marker="o",
            linewidth=2,
            label=label,
        )

    ax.axhline(16, color="0.25", linestyle="--", linewidth=1, label="full key")
    ax.set_title("Effect of Trace Resolution on XOR/HW CPA")
    ax.set_xlabel("Number of traces")
    ax.set_ylabel("Correct key bytes recovered")
    ax.set_ylim(-0.5, 16.5)
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def build_guess_and_time_data(
    plaintexts: np.ndarray,
    traces: np.ndarray,
    true_key: bytes,
    byte_idx: int,
    models: list[str],
    use_absolute: bool,
):
    guess_score_data = {}
    time_data = None

    for model_name in models:
        rankings, correlations = rank_byte_guesses(
            plaintexts,
            traces,
            byte_idx,
            model_name,
            use_absolute,
        )

        best_sample_by_guess = np.argmax(correlations, axis=1)
        best_raw_scores = correlations[np.arange(256), best_sample_by_guess]
        guess_score_data[model_name] = {
            "model": model_name,
            "byte_idx": byte_idx,
            "true_byte": true_key[byte_idx],
            "best_raw_scores": [float(value) for value in best_raw_scores],
            "best_samples": [int(value) for value in best_sample_by_guess],
            "top_guesses": rankings[:10],
        }

        if model_name == "xor_hw":
            correct_guess = true_key[byte_idx]
            best_wrong = next(entry["guess"] for entry in rankings if entry["guess"] != correct_guess)
            complement_guess = correct_guess ^ 0xFF
            time_data = {
                "model": model_name,
                "byte_idx": byte_idx,
                "correct_guess": {
                    "guess": correct_guess,
                    "correlations": [float(value) for value in correlations[correct_guess]],
                },
                "best_wrong_guess": {
                    "guess": best_wrong,
                    "correlations": [float(value) for value in correlations[best_wrong]],
                },
                "complement_guess": {
                    "guess": complement_guess,
                    "correlations": [float(value) for value in correlations[complement_guess]],
                },
            }

    return guess_score_data, time_data


def summarize_dataset(
    dataset_label: str,
    metadata: dict,
    plaintexts: np.ndarray,
    traces: np.ndarray,
    true_key: bytes,
    models: list[str],
    trace_counts: list[int],
    use_absolute: bool,
):
    usable_counts, accuracy_series = accuracy_vs_trace_count(
        plaintexts,
        traces,
        true_key,
        models,
        trace_counts,
        use_absolute,
    )

    full_results = {
        model_name: recover_key(plaintexts, traces, model_name, true_key, use_absolute)
        for model_name in models
    }

    return {
        "dataset_label": dataset_label,
        "metadata": metadata,
        "num_traces": int(len(plaintexts)),
        "trace_length": int(traces.shape[1]),
        "trace_counts": usable_counts,
        "accuracy_vs_traces": accuracy_series,
        "full_results": full_results,
    }


def main() -> None:
    args = parse_args()
    attacker_dataset_path = args.attacker_dataset.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    trace_counts = parse_csv_ints(args.trace_counts)
    models = parse_csv_models(args.models)
    metadata, plaintexts, traces = load_attacker_dataset(attacker_dataset_path)
    true_key = load_true_key(args, attacker_dataset_path)

    highres_summary = summarize_dataset(
        "high-res",
        metadata,
        plaintexts,
        traces,
        true_key,
        models,
        trace_counts,
        args.absolute_correlation,
    )

    model_comparison = []
    for model_name, result in highres_summary["full_results"].items():
        model_comparison.append(
            {
                "dataset_label": "high-res",
                "model": model_name,
                "correct_bytes": result["correct_bytes"],
                "recovered_key": result["recovered_key"],
            }
        )

    resolution_series = {
        "high-res": highres_summary["accuracy_vs_traces"].get("xor_hw", [])
    }

    coarse_summary = None
    coarse_dataset_path = resolve_optional_dataset(args.coarse_attacker_dataset)
    if coarse_dataset_path and coarse_dataset_path.exists():
        coarse_metadata, coarse_plaintexts, coarse_traces = load_attacker_dataset(
            coarse_dataset_path
        )
        coarse_summary = summarize_dataset(
            "coarse",
            coarse_metadata,
            coarse_plaintexts,
            coarse_traces,
            true_key,
            models,
            trace_counts,
            args.absolute_correlation,
        )
        for model_name, result in coarse_summary["full_results"].items():
            model_comparison.append(
                {
                    "dataset_label": "coarse",
                    "model": model_name,
                    "correct_bytes": result["correct_bytes"],
                    "recovered_key": result["recovered_key"],
                }
            )
        resolution_series["coarse"] = coarse_summary["accuracy_vs_traces"].get("xor_hw", [])

    guess_score_data, time_data = build_guess_and_time_data(
        plaintexts,
        traces,
        true_key,
        args.byte_idx,
        models,
        args.absolute_correlation,
    )

    summary = {
        "attacker_dataset": str(attacker_dataset_path),
        "true_key": true_key.hex(),
        "scoring": "absolute_correlation" if args.absolute_correlation else "signed_correlation",
        "models": models,
        "highres_summary": highres_summary,
        "coarse_summary": coarse_summary,
        "model_comparison": model_comparison,
    }

    write_json(output_dir / "attack_plot_summary.json", summary)
    write_json(output_dir / f"byte_{args.byte_idx:02d}_guess_scores.json", guess_score_data)
    if time_data is not None:
        write_json(output_dir / f"byte_{args.byte_idx:02d}_time_correlation.json", time_data)

    plot_accuracy_vs_traces(output_dir / "accuracy_vs_traces.png", highres_summary["accuracy_vs_traces"])
    plot_guess_scores(
        output_dir / f"byte_{args.byte_idx:02d}_guess_scores.png",
        guess_score_data,
        true_key[args.byte_idx],
    )
    if time_data is not None:
        plot_time_correlation(output_dir / f"byte_{args.byte_idx:02d}_time_correlation.png", time_data)
    plot_model_comparison(output_dir / "model_comparison.png", model_comparison)
    if len(resolution_series) > 1:
        plot_resolution_accuracy(output_dir / "resolution_accuracy_xor_hw.png", resolution_series)

    print(f"Wrote plot summaries and PNGs to {output_dir}")
    print(f"High-res recovered keys:")
    for model_name, result in highres_summary["full_results"].items():
        print(
            f"  {model_name}: {result['recovered_key']} "
            f"({result['correct_bytes']}/16 correct)"
        )


if __name__ == "__main__":
    main()
