"""Text to uncontracted (grade 1) Unified English Braille cells, and line wrap.

A cell is an int from 0 to 63. Bit k-1 is dot k. Unicode braille is U+2800 + cell.
"""

from .errors import BrlError

CAPITAL = 0x20             # dot 6
NUMERIC = 0x3C             # dots 3456
GRADE1 = 0x30              # dots 56
SPACE = 0


def bits(dots):
    """Turn a string of dot numbers such as "245" into a cell value."""
    value = 0
    for d in dots:
        value |= 1 << (int(d) - 1)
    return value


def _build_letters():
    first_ten = ["1", "12", "14", "145", "15", "124", "1245", "125", "24", "245"]
    table = {}
    for i, dots in enumerate(first_ten):
        table["abcdefghij"[i]] = bits(dots)                      # a-j
        table["klmnopqrst"[i]] = bits(dots) | bits("3")          # k-t: add dot 3
    for letter, src in zip("uvxyz", "abcde"):                    # u v x y z: add dots 3 and 6
        table[letter] = table[src] | bits("36")
    table["w"] = bits("2456")
    return table


LETTERS = _build_letters()
# Digits 1-9 and 0 use the cells of a-i and j.
DIGITS = {d: LETTERS["abcdefghij"[(int(d) - 1) % 10]] for d in "1234567890"}
PUNCTUATION = {
    ",": bits("2"), ".": bits("256"), "?": bits("236"), "!": bits("235"),
    "-": bits("36"), "'": bits("3"), ":": bits("25"), ";": bits("23"),
}
ALLOWED = (set(LETTERS) | {c.upper() for c in LETTERS} | set(DIGITS)
           | set(PUNCTUATION) | {" "})


def check_characters(text):
    """Raise BRL001 for the first character that rule 1 does not list."""
    for pos, ch in enumerate(text, start=1):
        if ch not in ALLOWED:
            raise BrlError("BRL001", f"unsupported character {ch!r} at position {pos}")


def _capital_words(text):
    """Return start indexes and member indexes of all-capital letter runs (2+ letters)."""
    starts, members = set(), set()
    i, n = 0, len(text)
    while i < n:
        if not text[i].isalpha():
            i += 1
            continue
        j = i
        while j < n and text[j].isalpha():
            j += 1
        run = text[i:j]
        if len(run) >= 2 and run.isupper():
            starts.add(i)
            members.update(range(i, j))
        i = j
    return starts, members


def translate(text):
    """Return the list of cells for text. Raise BRL001 or BRL002."""
    check_characters(text)
    if text.strip(" ") == "":
        raise BrlError("BRL002", "text is empty or has only spaces")
    word_starts, word_members = _capital_words(text)
    cells = []
    numeric = False
    n = len(text)
    for i, ch in enumerate(text):
        if ch in DIGITS:
            if not numeric:
                cells.append(NUMERIC)
                numeric = True
            cells.append(DIGITS[ch])
            continue
        if ch in ",." and numeric and i + 1 < n and text[i + 1] in DIGITS:
            cells.append(PUNCTUATION[ch])      # stays in numeric mode
            continue
        after_number = numeric
        numeric = False
        if ch.isalpha():
            if after_number and ch in "abcdefghij":
                cells.append(GRADE1)
            if i in word_starts:
                cells.extend([CAPITAL, CAPITAL])
            elif ch.isupper() and i not in word_members:
                cells.append(CAPITAL)
            cells.append(LETTERS[ch.lower()])
        elif ch == " ":
            cells.append(SPACE)
        else:
            cells.append(PUNCTUATION[ch])
    return cells


def to_unicode(cells):
    return "".join(chr(0x2800 + c) for c in cells)


def dot_numbers(cell):
    """Return the dot numbers of a cell, such as "1235". A blank cell gives "-"."""
    text = "".join(str(k) for k in range(1, 7) if cell >> (k - 1) & 1)
    return text or "-"


def dots_report(cells):
    """Format cells as a list of cell and dot numbers, one pair per cell."""
    return " | ".join(f"{to_unicode([c])} {dot_numbers(c)}" for c in cells)


def wrap(cells, max_cells, max_lines):
    """Greedy wrap at space cells. Raise BRL003 or BRL004."""
    words, current = [], []
    for c in cells:
        if c == SPACE:
            if current:
                words.append(current)
            current = []
        else:
            current.append(c)
    if current:
        words.append(current)
    for w in words:
        if len(w) > max_cells:
            raise BrlError("BRL003", f"a word of {len(w)} cells is longer than max_cells {max_cells}")
    lines, line = [], []
    for w in words:
        if not line:
            line = list(w)
        elif len(line) + 1 + len(w) <= max_cells:
            line += [SPACE] + w
        else:
            lines.append(line)
            line = list(w)
    lines.append(line)
    if len(lines) > max_lines:
        raise BrlError("BRL004", f"text needs {len(lines)} lines; max_lines is {max_lines}")
    return lines
