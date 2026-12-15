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


def agent_loop(width=660):
    """The structured mode's loop: the model's steps, the tools, Python's check and the briefing."""
    teal, line, fill, good, bad = '#16403f', '#8fa3a1', '#f3f5f4', '#0b6b2a', '#a4462a'
    mono = 'Consolas, Courier New, monospace'
    height = 164
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
           'aria-label="The agent loop in the structured mode">' % (width, height, width, height),
           '<defs>']
    for name, color in (('ink', INK2), ('good', good), ('bad', bad)):
        out.append('<marker id="loop-%s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                   'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker>' % (name, color))
    out.append('</defs>')

    def box(x, y, w, h, lines, title=True):
        out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="4" fill="%s" stroke="%s"/>' % (x, y, w, h, fill, line))
        first = y + h / 2 - (len(lines) - 1) * 7.5 + 3.5
        for i, (text, style) in enumerate(lines):
            font = mono if style == 'mono' else FONT
            size = 9.5 if style == 'mono' else (11 if style == 'title' else 10)
            weight = ' font-weight="600"' if style == 'title' else ''
            color = teal if style == 'title' else INK
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="%s" font-size="%s"%s fill="%s">%s'
                       '</text>' % (x + w / 2, first + i * 15, font, size, weight, color, escape(text)))

    def arrow(path, marker, color, label=None, at=None, anchor='middle'):
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.3" marker-end="url(#loop-%s)"/>'
                   % (path, color, marker))
        if label:
            out.append('<text x="%.1f" y="%.1f" text-anchor="%s" font-family="%s" font-size="9.5" fill="%s">%s</text>'
                       % (at[0], at[1], anchor, FONT, color, escape(label)))

    box(84, 2, 240, 38, [('Python tools: all the arithmetic', 'title'),
                         ('check_concentration · check_price_changes', 'mono')])
    box(0, 74, 88, 42, [('Question and', 'body'), ('portfolio CSV', 'body')])
    box(118, 64, 172, 62, [('qwen3:8b through Ollama', 'title'), ('one JSON action per step:', 'body'),
                           ('a tool call or final_answer', 'body')])
    box(362, 64, 166, 62, [('Python check', 'title'), ('every verdict and claim', 'body'),
                           ('looked up in the tool results', 'body')])
    box(576, 64, 84, 62, [('Briefing', 'title'), ('every sentence', 'body'), ('by Python', 'body')])
    arrow('M88,95 H116', 'ink', INK2)
    arrow('M184,64 V42', 'ink', INK2, 'call', (178, 57), 'end')
    arrow('M224,40 V62', 'ink', INK2, 'result', (230, 57), 'start')
    arrow('M290,95 H360', 'ink', INK2, 'final_answer', (325, 89))
    arrow('M528,95 H574', 'good', good, 'accepted', (551, 89))
    arrow('M445,126 V146 H204 V128', 'bad', bad, 'rejected: the problems go back to the model (at most 4 final answers)',
          (325, 159))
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
