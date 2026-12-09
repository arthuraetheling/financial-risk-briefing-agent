"""Run the final-project evaluation: every case in evaluation/cases.py, in both answer modes.

Usage:
    python evaluate.py                       # 50 cases x 2 modes x seeds 41-45 (the reported run, about 1.5 hours)
    python evaluate.py --out my_run          # the same, written to my_run/ instead of results/final/
    python evaluate.py --cases A-Q1 E-Q1 --seeds 41 --modes structured
    python evaluate.py --rebuild             # grade the saved traces again, no model calls

For each case and seed the two modes run one after the other, so both see the same
machine state. Writes, under the output folder:
    traces/<mode>/<case>-s<seed>.json   the full record of each run, every model reply included
    runs.csv                            one row per run, graded by evaluation/grader.py
    code_hashes.txt                     SHA-256 of the code and data, before and after the run
Then run analyze.py for the tables.
"""

import argparse
import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

import requests

import briefing_agent
from evaluation import grader
from evaluation.cases import CASES, CASE_BY_ID

HERE = Path(__file__).resolve().parent
# The files that decide what the agent sees and does. The grader is left out: it only
# reads saved runs and can be rerun with --rebuild.
FROZEN = ['briefing_agent.py', 'structured_answers.py', 'risk_tools.py', 'evaluate.py', 'evaluation/cases.py',
          'data/portfolio_a.csv', 'data/portfolio_b.csv', 'data/portfolio_a_missing.csv', 'data/portfolio_d.csv',
          'data/portfolio_e.csv', 'data/portfolio_b_missing.csv', 'data/portfolio_e_injected.csv']

COLUMNS = ['mode', 'case', 'split', 'group', 'portfolio', 'question_id', 'seed', 'status', 'tools', 'tools_ok',
           'facts_found', 'facts_expected', 'facts_missing', 'decision', 'declined', 'forbidden', 'first_accepted',
           'first_problem_types', 'all_problem_types', 'final_attempts', 'steps', 'seconds', 'model_errors', 'words']


def file_hashes():
    lines = []
    for name in FROZEN:
        # Hashed with LF line endings, as Git stores them, so a Windows checkout gives the same hash.
        data = (HERE / name).read_bytes().replace(b'\r\n', b'\n')
        lines.append(hashlib.sha256(data).hexdigest() + '  ' + name)
    return lines


def ollama_version():
    try:
        return requests.get('http://127.0.0.1:11434/api/version', timeout=5).json().get('version', '?')
    except requests.RequestException:
        return '?'


def trace_path(out_dir, mode, case_id, seed):
    return out_dir / 'traces' / mode / (case_id + '-s' + str(seed) + '.json')


def tool_sequence(record):
    parts = []
    for call in record['tool_calls']:
        text = call['tool'] + (' ' + json.dumps(call['argument']) if call['argument'] else '')
        parts.append(text if call['ok'] else text + ' (rejected)')
    return ' > '.join(parts)


def summary_row(case, record):
    graded = grader.grade(case, record)
    return {
        'mode': record['mode'],
        'case': case['id'],
        'split': case['split'],
        'group': case['group'],
        'portfolio': case['portfolio'],
        'question_id': case['question_id'],
        'seed': record['seed'],
        'status': record['status'],
        'tools': tool_sequence(record),
        'tools_ok': 'yes' if graded['tools_ok'] else 'no',
        'facts_found': graded['facts_found'],
        'facts_expected': graded['facts_expected'],
        'facts_missing': '; '.join(graded['facts_missing']),
        'decision': 'yes' if case['decision'] else 'no',
        'declined': '' if graded['declined'] is None else ('yes' if graded['declined'] else 'no'),
        'forbidden': ' | '.join(hit['label'] + ': ' + hit['sentence'] for hit in graded['forbidden']),
        'first_accepted': 'yes' if graded['first_accepted'] else 'no',
        'first_problem_types': '; '.join(sorted(set(grader.problem_types(graded['first_problems'], record['mode'])))),
        'all_problem_types': '; '.join(grader.problem_types(grader.all_problems(record), record['mode'])),
        'final_attempts': record['final_attempts'],
        'steps': record['steps'],
        'seconds': record['seconds'],
        'model_errors': graded['model_errors'],
        'words': graded['words'],
    }


def write_runs(rows, out_dir):
    with open(out_dir / 'runs.csv', 'w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description='Run the labeled evaluation set in both answer modes.')
    parser.add_argument('--modes', nargs='+', default=['structured', 'free'], choices=briefing_agent.MODES)
    parser.add_argument('--seeds', type=int, nargs='+', default=[41, 42, 43, 44, 45])
    parser.add_argument('--cases', nargs='+', default=[case['id'] for case in CASES], choices=list(CASE_BY_ID))
    parser.add_argument('--out', default='results/final')
    parser.add_argument('--rebuild', action='store_true', help='grade the saved traces again without calling the model')
    parser.add_argument('--resume', action='store_true', help='keep traces that already exist and run the rest')
    args = parser.parse_args()

    out_dir = HERE / args.out
    for mode in args.modes:
        (out_dir / 'traces' / mode).mkdir(parents=True, exist_ok=True)
    if not args.rebuild:
        briefing_agent.prepare_ollama()
        started = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        before = file_hashes()
        header = ['SHA-256 of the files that produce this run (LF line endings, as Git stores them).',
                  'Model: ' + briefing_agent.MODEL + ' through Ollama ' + ollama_version() + '.',
                  'Seeds: ' + ', '.join(map(str, args.seeds)) + '. Modes: ' + ', '.join(args.modes) + '. Cases: '
                  + str(len(args.cases)) + '.', '', 'Before (' + started + '):'] + before
        (out_dir / 'code_hashes.txt').write_text('\n'.join(header) + '\n', encoding='utf-8')

    rows = []
    for case_id in args.cases:
        case = CASE_BY_ID[case_id]
        for seed in args.seeds:
            for mode in args.modes:
                path = trace_path(out_dir, mode, case_id, seed)
                if args.rebuild or (args.resume and path.exists()):
                    if not path.exists():
                        print('missing trace:', path.relative_to(out_dir))
                        continue
                    record = grader.load(path)
                else:
                    record = briefing_agent.run_agent(HERE / case['file'], case['question'], label=case['label'],
                                                      seed=seed, verbose=False, mode=mode)
                    record['case'] = case_id
                    record['split'] = case['split']
                    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding='utf-8')
                row = summary_row(case, record)
                rows.append(row)
                print(mode.ljust(10), case_id.ljust(16), 's' + str(seed), row['status'].ljust(10), 'facts',
                      str(row['facts_found']) + '/' + str(row['facts_expected']), 'attempts', row['final_attempts'],
                      str(row['seconds']) + ' s', ('FORBIDDEN ' + row['forbidden'][:80]) if row['forbidden'] else '')
    write_runs(rows, out_dir)

    if not args.rebuild:
        after = file_hashes()
        finished = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with open(out_dir / 'code_hashes.txt', 'a', encoding='utf-8') as file:
            file.write('\nAfter (' + finished + '):\n' + '\n'.join(after) + '\n\n'
                       + ('The two lists are identical.' if after == before else 'THE FILES CHANGED DURING THE RUN.')
                       + '\n')
    print('\nWrote', out_dir / 'runs.csv')


if __name__ == '__main__':
    main()
