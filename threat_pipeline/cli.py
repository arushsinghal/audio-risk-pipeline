from __future__ import annotations

import argparse
from pathlib import Path

from .config import ThreatPipelineConfig
from .engine import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Parallel audio threat triage pipeline for Indian national security.",
    )

    parser.add_argument("--input", required=True, help="Input audio file or directory")
    parser.add_argument("--output-jsonl", required=True, help="Output JSONL path")
    parser.add_argument("--output-csv", default=None, help="Optional output CSV path")

    parser.add_argument("--workers", type=int, default=4, help="Parallel worker processes")
    parser.add_argument("--recursive", action="store_true", help="Recursively scan input directory")
    parser.add_argument("--max-files", type=int, default=None, help="Process only first N files")

    parser.add_argument("--whisper-model", default="large-v3", help="faster-whisper model size")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"], help="Inference device")
    parser.add_argument("--compute-type", default="int8", help="faster-whisper compute type")
    parser.add_argument("--language", default=None, help="ASR language hint (e.g., hi, en). Default auto")

    parser.add_argument("--medium-threshold", type=float, default=0.62)
    parser.add_argument("--high-threshold", type=float, default=0.80)

    return parser


def main() -> None:
    args = build_parser().parse_args()

    config = ThreatPipelineConfig(
        input_path=Path(args.input),
        output_jsonl=Path(args.output_jsonl),
        output_csv=Path(args.output_csv) if args.output_csv else None,
        recursive=args.recursive,
        workers=max(1, args.workers),
        max_files=args.max_files,
        whisper_model_size=args.whisper_model,
        whisper_device=args.device,
        whisper_compute_type=args.compute_type,
        whisper_language=args.language,
        medium_threshold=args.medium_threshold,
        high_threshold=args.high_threshold,
    )

    results = run_pipeline(config)

    total = len(results)
    threat_count = sum(1 for r in results if r.get("threat_label") in {"threat", "high_threat"})
    high_threat_count = sum(1 for r in results if r.get("threat_label") == "high_threat")
    review_count = sum(1 for r in results if r.get("review_required") is True)
    error_count = sum(1 for r in results if r.get("threat_label") == "error")

    print("Pipeline finished.")
    print(
        {
            "total": total,
            "threat": threat_count,
            "high_threat": high_threat_count,
            "review_required": review_count,
            "errors": error_count,
        }
    )
    print({"output_jsonl": str(config.output_jsonl), "output_csv": str(config.output_csv) if config.output_csv else None})


if __name__ == "__main__":
    main()
