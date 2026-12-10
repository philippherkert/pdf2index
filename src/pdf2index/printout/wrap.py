from collections.abc import Callable

from pdf2index.printout.atoms import Atom, Run

Measure = Callable[[str, bool, float], float]


def merged(runs: list[Run]) -> tuple[Run, ...]:
    out: list[Run] = []
    for text, bold in runs:
        if out and out[-1][1] == bold:
            out[-1] = (out[-1][0] + text, bold)
        else:
            out.append((text, bold))
    return tuple(out)


def atom_width(atom: Atom, measure: Measure, size: float) -> float:
    return sum(measure(text, bold, size) for text, bold in atom.runs)


def split_by_characters(atom: Atom, limit: float, measure: Measure, size: float) -> list[Atom]:
    pieces: list[list[Run]] = [[]]
    used = 0.0
    for text, bold in atom.runs:
        for char in text:
            width = measure(char, bold, size)
            if pieces[-1] and used + width > limit:
                pieces.append([])
                used = 0.0
            pieces[-1].append((char, bold))
            used += width
    return [Atom(merged(piece), glued=position > 0) for position, piece in enumerate(pieces)]


def wrap_atoms(atoms: list[Atom], first_width: float, next_width: float, measure: Measure, size: float):
    space = measure(" ", False, size)
    lines: list[tuple[Run, ...]] = []
    current: list[Run] = []
    used = 0.0

    def flush() -> None:
        nonlocal current, used
        lines.append(merged(current))
        current, used = [], 0.0

    def limit() -> float:
        return first_width if not lines else next_width

    for atom in atoms:
        pending = [atom]
        if atom_width(atom, measure, size) > next_width:
            pending = split_by_characters(atom, next_width, measure, size)
        for piece in pending:
            width = atom_width(piece, measure, size)
            gap = 0.0 if not current or piece.glued else space
            if current and used + gap + width > limit():
                flush()
                gap = 0.0
            if gap:
                current.append((" ", False))
            current.extend(piece.runs)
            used += gap + width
    if current:
        flush()
    return lines
