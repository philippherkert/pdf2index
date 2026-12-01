import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class ProgressEvent:
    stage: str
    done: int
    total: int
    elapsed: float
    eta: float | None
    detail: str = ""


ProgressCallback = Callable[[ProgressEvent], None]


def estimate_eta(elapsed: float, done: int, total: int) -> float | None:
    if done >= total:
        return 0.0
    if done == 0:
        return None
    return elapsed / done * (total - done)


class Tracker:
    def __init__(self, callback: ProgressCallback | None):
        self.callback = callback
        self.stage = ""
        self.total = 0
        self.done = 0
        self.started = time.monotonic()

    def start(self, stage: str, total: int) -> None:
        self.stage, self.total, self.done = stage, total, 0
        self.started = time.monotonic()
        self.emit()

    def advance(self, steps: int = 1) -> None:
        self.done = min(self.total, self.done + steps)
        self.emit()

    def finish(self) -> None:
        self.done = self.total
        self.emit()

    def note(self, stage: str, detail: str) -> None:
        if self.callback is not None:
            self.callback(ProgressEvent(stage, 1, 1, 0.0, 0.0, detail))

    def emit(self) -> None:
        if self.callback is None:
            return
        elapsed = time.monotonic() - self.started
        eta = estimate_eta(elapsed, self.done, self.total)
        self.callback(ProgressEvent(self.stage, self.done, self.total, elapsed, eta))
