import argparse
import json
import math
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET_CANDIDATES = [
    SCRIPT_DIR / "data" / "aes_trace_dataset_2000_hires_attacker.json",
    SCRIPT_DIR / "data" / "aes_trace_dataset_2000_attacker.json",
    SCRIPT_DIR / "data" / "aes_trace_dataset_attacker.json",
    SCRIPT_DIR.parent / "data" / "aes_trace_dataset_attacker.json",
]


AES_SBOX = [
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a simple CPA-style key recovery experiment on an attacker dataset."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        help="Attacker dataset JSON path. Defaults to the first matching file in scripts/data or data.",
    )
    parser.add_argument(
        "--model",
        choices=["xor_hw", "sbox_hw"],
        default="xor_hw",
        help="Leakage model to use. xor_hw matches the current RTL trace better than sbox_hw.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=3,
        help="How many top guesses to print for each key byte.",
    )
    parser.add_argument(
        "--absolute-correlation",
        action="store_true",
        help="Rank guesses by absolute correlation magnitude instead of signed correlation.",
    )
    return parser.parse_args()


def resolve_dataset_path(requested_path: Path | None) -> Path:
    if requested_path is not None:
        return requested_path.resolve()

    for candidate in DEFAULT_DATASET_CANDIDATES:
        if candidate.exists():
            return candidate

    raise FileNotFoundError(
        "Could not find an attacker dataset in scripts/data or data. "
        "Pass --dataset explicitly."
    )


def load_attacker_dataset(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    metadata = data["metadata"]
    traces = data["traces"]
    plaintext_matrix = [bytes.fromhex(entry["plaintext_hex"]) for entry in traces]
    trace_matrix = [entry["trace"] for entry in traces]

    return metadata, plaintext_matrix, trace_matrix


def HW(x: int) -> int:
    return x.bit_count()


def HD(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def sbox(x: int) -> int:
    return AES_SBOX[x]


def correlation(xs, ys) -> float:
    if len(xs) != len(ys):
        raise ValueError("Inputs must have the same length")
    if not xs:
        raise ValueError("Inputs must not be empty")

    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    denom_x = sum((x - mean_x) ** 2 for x in xs)
    denom_y = sum((y - mean_y) ** 2 for y in ys)
    denominator = math.sqrt(denom_x * denom_y)

    if denominator == 0.0:
        return 0.0

    return numerator / denominator


def build_model(plaintext_matrix, byte_idx: int, guess: int, model_name: str):
    if model_name == "xor_hw":
        return [HW(plaintext[byte_idx] ^ guess) for plaintext in plaintext_matrix]
    if model_name == "sbox_hw":
        return [HW(sbox(plaintext[byte_idx] ^ guess)) for plaintext in plaintext_matrix]
    raise ValueError(f"Unsupported model: {model_name}")


def score_key_guess(
    plaintext_matrix,
    trace_columns,
    byte_idx: int,
    guess: int,
    model_name: str,
    use_absolute: bool,
):
    model = build_model(plaintext_matrix, byte_idx, guess, model_name)
    best_score = -1.0
    best_sample = None
    best_raw_score = 0.0

    for sample_idx, measured in enumerate(trace_columns):
        raw_score = correlation(model, measured)
        score = abs(raw_score) if use_absolute else raw_score
        if score > best_score:
            best_score = score
            best_sample = sample_idx
            best_raw_score = raw_score

    return best_score, best_sample, best_raw_score


def rank_key_guesses(
    plaintext_matrix,
    trace_columns,
    byte_idx: int,
    model_name: str,
    use_absolute: bool,
):
    rankings = []

    for guess in range(256):
        score, sample_idx, raw_score = score_key_guess(
            plaintext_matrix,
            trace_columns,
            byte_idx,
            guess,
            model_name,
            use_absolute,
        )
        rankings.append(
            {
                "guess": guess,
                "score": score,
                "sample_idx": sample_idx,
                "raw_score": raw_score,
            }
        )

    rankings.sort(key=lambda entry: entry["score"], reverse=True)
    return rankings


def recover_key(plaintext_matrix, trace_matrix, model_name: str, top_k: int, use_absolute: bool):
    trace_columns = list(zip(*trace_matrix))
    results = []

    for byte_idx in range(16):
        rankings = rank_key_guesses(
            plaintext_matrix,
            trace_columns,
            byte_idx,
            model_name,
            use_absolute,
        )
        results.append(
            {
                "byte_idx": byte_idx,
                "best": rankings[0],
                "top_guesses": rankings[:top_k],
            }
        )

    return results


def main():
    args = parse_args()
    dataset_path = resolve_dataset_path(args.dataset)
    metadata, plaintext_matrix, trace_matrix = load_attacker_dataset(dataset_path)
    results = recover_key(
        plaintext_matrix,
        trace_matrix,
        args.model,
        args.top_k,
        args.absolute_correlation,
    )

    key_bytes = bytes(result["best"]["guess"] for result in results)
    print(
        f"Loaded {metadata['num_traces']} traces from {dataset_path} with "
        f"{metadata['trace_length']} samples each."
    )
    if "sample_period" in metadata:
        print(f"Sample period: {metadata['sample_period']} simulator time units")
    print(f"Model: {args.model}")
    print(
        "Scoring: "
        + ("absolute correlation magnitude" if args.absolute_correlation else "signed correlation")
    )
    print(f"Recovered key guess: {key_bytes.hex()}")

    for result in results:
        best = result["best"]
        top_guess_text = ", ".join(
            f"0x{entry['guess']:02x}@{entry['raw_score']:.4f}/s{entry['sample_idx']}"
            for entry in result["top_guesses"]
        )
        print(
            f"byte {result['byte_idx']:02d}: "
            f"best=0x{best['guess']:02x} "
            f"score={best['raw_score']:.4f} "
            f"sample={best['sample_idx']} "
            f"top={top_guess_text}"
        )


if __name__ == "__main__":
    main()
