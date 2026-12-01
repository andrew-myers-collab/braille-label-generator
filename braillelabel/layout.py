"""Place dots on the plate. All sizes in mm; y is measured from the top edge."""

from dataclasses import dataclass

from .braille import to_unicode, translate, wrap


@dataclass(frozen=True)
class Layout:
    text: str
    cells: list          # all cells of the text, spaces included
    lines: list          # cells per wrapped line
    dots: list           # (x, y_from_top) of every dot
    width: float
    height: float
    thickness: float
    params: object

    @property
    def cells_max(self):
        return max(len(line) for line in self.lines)

    @property
    def braille(self):
        return to_unicode(self.cells)


def dot_positions(lines, p):
    """Return one (x, y_from_top) pair per raised dot."""
    dots = []
    for l, line in enumerate(lines):
        for c, cell in enumerate(line):
            for k in range(1, 7):
                if not cell >> (k - 1) & 1:
                    continue
                col = 0 if k <= 3 else 1
                row = (k - 1) % 3
                x = p.margin + p.base / 2 + c * p.cell_pitch + col * p.dot_pitch
                y = p.margin + p.base / 2 + l * p.line_pitch + row * p.dot_pitch
                dots.append((x, y))
    return dots


def plate_size(cells_max, n_lines, p):
    width = 2 * p.margin + p.base + (cells_max - 1) * p.cell_pitch + p.dot_pitch
    height = 2 * p.margin + p.base + (n_lines - 1) * p.line_pitch + 2 * p.dot_pitch
    return width, height


def build_layout(text, p):
    """Translate, wrap and place one label. Raise BrlError for bad input."""
    cells = translate(text)
    lines = wrap(cells, p.max_cells, p.max_lines)
    cells_max = max(len(line) for line in lines)
    width, height = plate_size(cells_max, len(lines), p)
    return Layout(text, cells, lines, dot_positions(lines, p), width, height, p.thickness, p)
