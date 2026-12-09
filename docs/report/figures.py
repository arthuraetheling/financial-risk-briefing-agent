"""SVG figures for the report, written from the result counts (no plotting library)."""

from html import escape

INK = '#191919'
INK2 = '#666666'
SURFACE = '#ffffff'
GRID = '#e7e7e7'
# Status palette (good / warning / critical) for the outcome of a run, plus a neutral gray
# for runs that ended without a briefing. Labels inside: white, near-black on warning.
OUTCOMES = [
    ('correct', 'Accepted, no problem', '#0aac23', '#ffffff'),
    ('minor', 'Accepted, minor problem', '#fbb315', '#0b0b0b'),
    ('major', 'Accepted, major error', '#dc3c3d', '#ffffff'),
    ('none', 'Not accepted', '#8a8a8a', '#ffffff'),
]
FONT = "Segoe UI, Calibri, Arial, sans-serif"


def text_width(text, size):
    # Rough width of Segoe UI text, enough to decide whether a label fits inside a block.
    return len(text) * size * 0.6


def segmented_bars(rows, width=640):
    """rows: [(label, {'correct': n, 'minor': n, 'major': n, 'none': n})]."""
    label_w, bar_h, gap_y, top = 150, 28, 14, 34
    plot_w = width - label_w - 8
    height = top + len(rows) * (bar_h + gap_y) + 6
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
           'aria-label="Outcome of every run, by answer mode and case split">' % (width, height, width, height),
           '<rect width="100%%" height="100%%" fill="%s"/>' % SURFACE]
    # Legend, in block order, starting at the left edge.
    x = 0
    for key, name, fill, _ in OUTCOMES:
        out.append('<rect x="%d" y="6" width="10" height="10" rx="2" fill="%s"/>' % (x, fill))
        out.append('<text x="%d" y="15" font-family="%s" font-size="10.5" fill="%s">%s</text>'
                   % (x + 14, FONT, INK2, escape(name)))
        x += 14 + text_width(name, 10.5) + 16
    for i, (label, counts) in enumerate(rows):
        y = top + i * (bar_h + gap_y)
        total = sum(counts.values())
        lines = label.split('\n')
        for j, line in enumerate(lines):
            out.append('<text x="0" y="%.1f" font-family="%s" font-size="11" fill="%s"%s>%s</text>'
                       % (y + bar_h / 2 + 4 + (j - (len(lines) - 1) / 2) * 12.5, FONT, INK,
                          ' font-weight="600"' if j == 0 else '', escape(line)))
        x = label_w
        for key, name, fill, ink in OUTCOMES:
            n = counts.get(key, 0)
            if not n:
                continue
            w = plot_w * n / total
            out.append('<rect x="%.2f" y="%d" width="%.2f" height="%d" rx="4" fill="%s"><title>%s: %d of %d</title>'
                       '</rect>' % (x + 1, y, max(w - 2, 0.5), bar_h, fill, escape(name), n, total))
            share = '%d%%' % round(100 * n / total)
            if text_width(share, 11) + 10 <= w - 2:
                out.append('<text x="%.2f" y="%.1f" font-family="%s" font-size="11" font-weight="600" fill="%s">%s'
                           '</text>' % (x + 6, y + bar_h / 2 + 4, FONT, ink, share))
            x += w
    out.append('</svg>')
    return '\n'.join(out)


if __name__ == '__main__':  # a demo with made-up counts, for checking the layout
    demo = segmented_bars([
        ('Free text\ndev, 75 runs', {'correct': 52, 'minor': 6, 'major': 10, 'none': 7}),
        ('Structured\ndev, 75 runs', {'correct': 70, 'minor': 2, 'major': 0, 'none': 3}),
        ('Free text\ntest, 175 runs', {'correct': 110, 'minor': 20, 'major': 30, 'none': 15}),
        ('Structured\ntest, 175 runs', {'correct': 150, 'minor': 8, 'major': 2, 'none': 15}),
    ])
    open('figure_demo.svg', 'w', encoding='utf-8').write(demo)
    print('wrote figure_demo.svg')
