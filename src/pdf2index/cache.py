import dataclasses
import gzip
import hashlib
import json
from pathlib import Path

from platformdirs import user_cache_dir

from pdf2index.analysis import BookAnalysis
from pdf2index.settings import Settings
from pdf2index.tagging import tagging_enabled

PIPELINE_VERSION = "2.6.0"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def cache_path(settings: Settings, sha256: str, variant: str, version: str = PIPELINE_VERSION) -> Path | None:
    if not settings.cache:
        return None
    directory = settings.cache_dir or Path(user_cache_dir("pdf2index"))
    return directory / f"{sha256}-{version}-{variant}.json.gz"


def cache_file(settings: Settings, sha256: str) -> Path | None:
    return cache_path(settings, sha256, "tagged" if tagging_enabled(settings) else "plain")


def load_analysis(file: Path | None) -> BookAnalysis | None:
    if file is None or not file.exists():
        return None
    try:
        with gzip.open(file, "rt", encoding="utf-8") as stream:
            return BookAnalysis(**json.load(stream))
    except (OSError, ValueError, TypeError):
        return None


def store_analysis(file: Path | None, analysis: BookAnalysis) -> None:
    if file is None:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    partial = file.with_suffix(".partial")
    with gzip.open(partial, "wt", encoding="utf-8") as stream:
        json.dump(dataclasses.asdict(analysis), stream)
    partial.replace(file)
