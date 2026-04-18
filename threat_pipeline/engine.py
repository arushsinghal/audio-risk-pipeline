from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path
from typing import Iterable

import pandas as pd
from tqdm import tqdm

from .config import ThreatPipelineConfig
from .worker import init_worker, process_audio_file


def discover_audio_files(
    input_path: Path,
    recursive: bool,
    extensions: tuple[str, ...],
) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() in extensions:
            return [input_path]
        return []

    pattern = "**/*" if recursive else "*"
    return sorted(
        p for p in input_path.glob(pattern)
        if p.is_file() and p.suffix.lower() in extensions
    )


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    _ensure_parent(path)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_csv(path: Path, rows: list[dict]) -> None:
    _ensure_parent(path)
    pd.DataFrame(rows).to_csv(path, index=False)


def run_pipeline(config: ThreatPipelineConfig) -> list[dict]:
    cfg = config.resolved()
    audio_files = discover_audio_files(
        cfg.input_path,
        recursive=cfg.recursive,
        extensions=cfg.normalized_extensions(),
    )

    if cfg.max_files:
        audio_files = audio_files[: cfg.max_files]

    if not audio_files:
        raise FileNotFoundError(
            f"No audio files found under {cfg.input_path} with extensions {cfg.normalized_extensions()}"
        )

    worker_cfg = asdict(cfg)
    worker_cfg["input_path"] = str(cfg.input_path)
    worker_cfg["output_jsonl"] = str(cfg.output_jsonl)
    worker_cfg["output_csv"] = str(cfg.output_csv) if cfg.output_csv else None

    results: list[dict] = []

    with ProcessPoolExecutor(
        max_workers=cfg.workers,
        initializer=init_worker,
        initargs=(worker_cfg,),
    ) as pool:
        futures = [pool.submit(process_audio_file, str(path)) for path in audio_files]

        for fut in tqdm(as_completed(futures), total=len(futures), desc="Processing audio"):
            results.append(fut.result())

    results.sort(key=lambda x: x.get("audio_path", ""))
    _write_jsonl(cfg.output_jsonl, results)

    if cfg.output_csv:
        _write_csv(cfg.output_csv, results)

    return results
