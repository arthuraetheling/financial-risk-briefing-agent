"""Build docs/Final_Project_Report.pdf from docs/report/report.html.

Usage (from the project folder):
    python docs/report/build_report.py

The text of the report is in report.html. This script draws Figure 1 (the agent loop)
and writes Figure 2 from results/final/runs.csv and results/final/review_labels.csv (the
same counts as analyze.py), puts them where report.html has <!--LOOP--> and <!--FIGURE2-->,
and prints the page to PDF with Playwright's Chromium (pip install playwright, then:
playwright install chromium).
To add the video link, edit VIDEO_LINK below and run the script again.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import analyze  # noqa: E402
from figures import agent_loop, segmented_bars  # noqa: E402

VIDEO_LINK = ''  # put the link to the recorded presentation here
REPO_LINK = 'https://github.com/arthuraetheling/financial-risk-briefing-agent'


def outcome_counts(rows, mode, split):
    group = [r for r in rows if r['mode'] == mode and r['split'] == split]
    counts = {'correct': 0, 'minor': 0, 'major': 0, 'none': 0}
    for r in group:
        if r['status'] != 'accepted':
            counts['none'] += 1
        elif r['review'] == 'major':
            counts['major'] += 1
        elif r['review'] == 'minor':
            counts['minor'] += 1
        else:
            counts['correct'] += 1
    return counts, len(group)


def figure2(rows):
    bars = []
    for split in ('dev', 'test'):
        for mode, name in (('free', 'Free text'), ('structured', 'Structured')):
            counts, n = outcome_counts(rows, mode, split)
            bars.append((name + '\n' + split + ', ' + str(n) + ' runs', counts))
    return segmented_bars(bars, width=660)


def main():
    rows, reviewed = analyze.read_rows(ROOT / 'results' / 'final')
    if not reviewed:
        sys.exit('results/final/review_labels.csv is missing: the figure needs the review labels.')
    html = (HERE / 'report.html').read_text(encoding='utf-8')
    video = ('<a href="%s">%s</a>' % (VIDEO_LINK, VIDEO_LINK)) if VIDEO_LINK else 'uploaded with this report'
    html = html.replace('<!--LOOP-->', agent_loop()).replace('<!--FIGURE2-->', figure2(rows))
    html = html.replace('<!--VIDEO-->', video)
    html = html.replace('<!--REPO-->', '<a href="%s">%s</a>' % (REPO_LINK, REPO_LINK.replace('https://', '')))
    built = HERE / '_built.html'
    built.write_text(html, encoding='utf-8')
    from playwright.sync_api import sync_playwright
    out = ROOT / 'docs' / 'Final_Project_Report.pdf'
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(built.as_uri())
        page.pdf(path=str(out), format='Letter', print_background=True, prefer_css_page_size=True)
        browser.close()
    built.unlink()
    print('Wrote', out)


if __name__ == '__main__':
    main()
