import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
BIN = VENV / ("Scripts" if sys.platform == "win32" else "bin")
MODEL_WHEEL = (
    "https://github.com/explosion/spacy-models/releases/download/"
    "en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"
)
STEPS = [
    ["ruff", "format", "--check", "."],
    ["ruff", "check", "."],
    ["python", "-m", "pytest", "-q"],
]


def run(command: list[str]) -> None:
    print("$", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def ensure_environment() -> None:
    if not BIN.exists():
        venv.create(VENV, with_pip=True)
    run([str(BIN / "python"), "-m", "pip", "install", "-q", "-e", ".[dev,nlp]", MODEL_WHEEL])


def main() -> int:
    try:
        ensure_environment()
        for step in STEPS:
            run([str(BIN / step[0]), *step[1:]])
    except subprocess.CalledProcessError as error:
        print(f"gate failed: {' '.join(error.cmd)}", file=sys.stderr)
        return 1
    print("gate passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
