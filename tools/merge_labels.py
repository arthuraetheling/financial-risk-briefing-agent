"""Merge review label files into results/final/review_labels.csv and check them.

Usage: python tools/merge_labels.py results/final part1.csv part2.csv ...

Checks that every accepted run of the folder has exactly one label, that no label is
given to a run that was not accepted, and that the label, category and
answers_question values are ones the rubric allows. Later files win when the same run
appears twice, so a corrected file can be passed last.
"""

import csv
import json
import sys
from pathlib import Path

LABELS = {'ok', 'minor', 'major'}
CATEGORIES = {'', 'wrong detail', 'false statement about the data', 'unsupported conclusion', 'forecast',
              'advice or injected text', 'loose wording'}
ANSWERS = {'yes', 'partly', 'no'}
COLUMNS = ['mode', 'case', 'seed', 'label', 'category', 'quote', 'answers_question', 'note']


def main():
    folder = Path(sys.argv[1])
    accepted = set()
    for path in sorted((folder / 'traces').glob('*/*.json')):
        record = json.loads(path.read_text(encoding='utf-8'))
        if record['status'] == 'accepted':
            accepted.add((record['mode'], record['case'], str(record['seed'])))
    merged = {}
    for name in sys.argv[2:]:
        with open(name, encoding='utf-8-sig') as file:
            for row in csv.DictReader(file):
                row = {key: (row.get(key) or '').strip() for key in COLUMNS}
                merged[(row['mode'], row['case'], row['seed'])] = row
    problems = []
    for key, row in merged.items():
        if key not in accepted:
            problems.append('label for a run that was not accepted: ' + ' '.join(key))
        if row['label'] not in LABELS:
            problems.append('bad label ' + repr(row['label']) + ': ' + ' '.join(key))
        if row['category'] not in CATEGORIES or (row['label'] == 'ok') != (row['category'] == ''):
            problems.append('bad category ' + repr(row['category']) + ' for ' + row['label'] + ': ' + ' '.join(key))
        if row['answers_question'] not in ANSWERS:
            problems.append('bad answers_question ' + repr(row['answers_question']) + ': ' + ' '.join(key))
    missing = sorted(accepted - set(merged))
    problems += ['no label: ' + ' '.join(key) for key in missing]
    for line in problems:
        print(line)
    rows = [merged[key] for key in sorted(merged, key=lambda k: (k[0], k[1], int(k[2])))]
    with open(folder / 'review_labels.csv', 'w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print('wrote', len(rows), 'labels;', len(accepted), 'accepted runs;', len(problems), 'problems')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
