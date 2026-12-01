"""SVG preview. 1 SVG unit = 1 mm. The y axis points down, as in the layout."""

from xml.sax.saxutils import escape

TOP_SPACE = 7.0      # mm above the plate for the print text
BOTTOM_SPACE = 7.0   # mm below the plate for the caption


def svg_text(layout):
    p = layout.params
    w, h = layout.width, layout.height
    total = h + TOP_SPACE + BOTTOM_SPACE
    caption = (f"preset {p.name}: base {p.base} mm, height {p.height} mm, "
               f"dot pitch {p.dot_pitch} mm, cell pitch {p.cell_pitch} mm")
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{total:.2f}mm" '
        f'viewBox="0 {-TOP_SPACE:.2f} {w:.2f} {total:.2f}">',
        f'<text x="0" y="-2.5" font-family="sans-serif" font-size="4">{escape(layout.text)}</text>',
        f'<rect x="0" y="0" width="{w:.2f}" height="{h:.2f}" fill="#f2f2f2" stroke="#000" '
        'stroke-width="0.3"/>',
    ]
    r = p.base / 2
    for x, y in layout.dots:
        parts.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r:.3f}" fill="#555"/>')
    parts.append(f'<text x="0" y="{h + 5:.2f}" font-family="sans-serif" font-size="2.2">'
                 f'{escape(caption)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def write_svg(layout, path):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg_text(layout))
