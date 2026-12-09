"""How reliable is the review? A second, independent reading of a random sample.

Usage:
    python tools/second_reader.py sample results/final --mode free --runs 20 --split dev
        prints the sampled runs (fixed random seed), for the second reader
    python tools/second_reader.py compare results/final second_reader.csv
        compares the second reader's labels with review_labels.csv

The second reader labels the sample with the same rubric, without seeing the first
labels. "compare" reports the agreement on the label (ok, minor, major), on major
against the rest, and on answers_question, with Cohen's kappa for each.
"""

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation import stats  # noqa: E402


def read_labels(path):
    with open(path, encoding='utf-8') as file:
        return {(row['mode'], row['case'], str(row['seed'])): row for row in csv.DictReader(file)}


def sample(folder, mode, runs, split=None):
    """A random sample (fixed seed) of the accepted runs of one mode, optionally of one split."""
    import json
    keys = []
    for path in sorted((Path(folder) / 'traces' / mode).glob('*.json')):
        record = json.loads(path.read_text(encoding='utf-8'))
        if record['status'] == 'accepted' and (split is None or record.get('split') == split):
            keys.append((mode, record['case'], str(record['seed'])))
    for key in sorted(random.Random(7374).sample(keys, runs)):
        print(key[1], key[2])


def compare(folder, second_path):
    first = read_labels(Path(folder) / 'review_labels.csv')
    second = read_labels(second_path)
    keys = sorted(key for key in second if key in first)
    print('briefings read twice:', len(keys))
    for name, value in (('label (ok / minor / major)', lambda row: row['label']),
                        ('major error or not', lambda row: row['label'] == 'major'),
                        ('answers the question (yes / partly / no)', lambda row: row['answers_question'])):
        a = [value(first[key]) for key in keys]
        b = [value(second[key]) for key in keys]
        agree = sum(x == y for x, y in zip(a, b))
        print('%s: agree on %d of %d, Cohen\'s kappa %.2f' % (name, agree, len(keys), stats.cohen_kappa(a, b)))
    for key in keys:
        if first[key]['label'] != second[key]['label']:
            print('  differ:', key[1], 's' + key[2], '| first:', first[key]['label'], '| second:', second[key]['label'],
                  '|', second[key].get('quote', '')[:90])


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'sample':
        mode = sys.argv[sys.argv.index('--mode') + 1] if '--mode' in sys.argv else 'free'
        runs = int(sys.argv[sys.argv.index('--runs') + 1]) if '--runs' in sys.argv else 40
        split = sys.argv[sys.argv.index('--split') + 1] if '--split' in sys.argv else None
        sample(sys.argv[2], mode, runs, split)
    elif len(sys.argv) == 4 and sys.argv[1] == 'compare':
        compare(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
