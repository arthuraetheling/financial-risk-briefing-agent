"""Print the answers of a run folder, grouped by case, for the review.

Usage:
    python tools/review_sheet.py results/final                 # every case, both modes
    python tools/review_sheet.py results/final --mode free --cases B-Q1 E-Q1
    python tools/review_sheet.py results/final --rejected      # the last answer of each rejected run

For each case it prints the question, the note from evaluation/cases.py about what a
correct answer says, and then each run's answer the way the grader reads it (the
model's own text in free mode, Python's sentences in structured mode). The review
labels go into review_labels.csv in the same folder.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from briefing_agent import parse_action  # noqa: E402
from evaluation import grader  # noqa: E402
from evaluation.cases import CASES  # noqa: E402


def last_answer(record):
    answer = None
    for step in record['trace']:
        if step.get('model_reply') is None:
            continue
        proposal, error = parse_action(step['model_reply'])
        if not error and proposal['action'] == 'final_answer':
            answer = proposal['argument']
    return answer


def main():
    parser = argparse.ArgumentParser(description='Print answers for the review.')
    parser.add_argument('folder')
    parser.add_argument('--mode', choices=['free', 'structured'])
    parser.add_argument('--cases', nargs='+')
    parser.add_argument('--rejected', action='store_true', help='print the last answer of rejected runs instead')
    args = parser.parse_args()
    folder = Path(args.folder)
    modes = [args.mode] if args.mode else ['free', 'structured']
    for case in CASES:
        if args.cases and case['id'] not in args.cases:
            continue
        printed_header = False
        for mode in modes:
            for path in sorted((folder / 'traces' / mode).glob(case['id'] + '-s*.json')):
                record = grader.load(path)
                if args.rejected == (record['status'] == 'accepted'):
                    continue
                if not printed_header:
                    print('\n' + '=' * 100 + '\n' + case['id'] + ' (' + case['label'] + '): ' + case['question'])
                    if case['note']:
                        print('NOTE: ' + case['note'])
                    printed_header = True
                if args.rejected:
                    text = json.dumps(last_answer(record), ensure_ascii=False)
                else:
                    text = grader.answer_text(record)
                graded = grader.grade(case, record)
                flags = [hit['label'] for hit in graded['forbidden']]
                print('\n--- ' + mode + ' s' + str(record['seed']) + ' | ' + record['status'] + ' | attempts '
                      + str(record['final_attempts']) + (' | FORBIDDEN: ' + ', '.join(flags) if flags else '')
                      + (' | missing facts: ' + '; '.join(graded['facts_missing']) if graded['facts_missing'] else ''))
                print(text)


if __name__ == '__main__':
    main()
