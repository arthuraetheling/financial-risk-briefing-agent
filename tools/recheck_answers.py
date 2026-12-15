"""Recheck a saved run without the model: the numbers in the accepted briefings, and every
claim in every structured final answer.

Usage: python tools/recheck_answers.py results/final

1. Every number in an accepted briefing is looked up in the tool results of the same run
   (dates left out, as in the checks). A structured briefing is Python's own text, so each
   number has to be there exactly. A free-text answer was accepted by the free-text check,
   which allows rounding to the digits written ("44" for 43.98), so the numbers that match
   only after rounding are counted and listed.
2. At run time, an answer with more than four claims was sent back before any of its claims
   was looked up. Here every claim of every structured final answer, accepted or not, is
   checked one by one with the structured check's own lookup, and the rejected claims are
   listed by reason.
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import briefing_agent  # noqa: E402
import structured_answers  # noqa: E402

NO_FIELD = re.compile(r'is not a field for|must have exactly subject, field and value|is not a ticker, a sector')
MISSING = re.compile(r'not available|unknown|no known value|cannot be identified|has no price')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def tool_results(record, before=None):
    """The successful tool results of a run, in order; with before, only those of earlier steps."""
    ok_steps = {call['step'] for call in record['tool_calls'] if call['ok']}
    return [step['result'] for step in record['trace']
            if step.get('step') in ok_steps and 'model_reply' in step and (before is None or step['step'] < before)]


def check_numbers(folder):
    print('1. Numbers in the accepted briefings, against the tool results of the same run')
    unmatched_total = 0
    for mode, name in (('structured', 'structured'), ('free', 'free text')):
        runs = exact = 0
        rounded, unmatched = [], []
        for path in sorted(Path(folder, 'traces', mode).glob('*.json')):
            record = load(path)
            if record['status'] != 'accepted':
                continue
            runs += 1
            allowed = briefing_agent.allowed_numbers(tool_results(record), record['question'])
            answer = record['final_answer']
            parts = ([record['briefing']] if mode == 'structured'
                     else [answer['summary']] + answer['findings'] + answer['cannot_establish'])
            for part in parts:
                for token in briefing_agent.numbers_in(part):
                    if float(token.replace(',', '')) in allowed:
                        exact += 1
                    elif mode == 'free' and briefing_agent.is_grounded(token, allowed):
                        rounded.append('%s: "%s" in "%s"' % (path.stem, token, part[:70]))
                    else:
                        unmatched.append('%s: "%s"' % (path.stem, token))
        line = '   %-10s %d accepted, %d numbers: %d in the tool results' % (
            name, runs, exact + len(rounded) + len(unmatched), exact)
        if mode == 'free':
            line += ', %d only after rounding' % len(rounded)
        print(line + ', %d not at all' % len(unmatched))
        for row in rounded + unmatched:
            print('      ' + row)
        unmatched_total += len(unmatched)
    return unmatched_total


def check_claims(folder):
    print('2. Every claim in every structured final answer, looked up one by one')
    total = passed = no_field = 0
    rejected = defaultdict(list)
    for path in sorted(Path(folder, 'traces', 'structured').glob('*.json')):
        record = load(path)
        answers = 0
        for step in record['trace']:
            if not step.get('model_reply'):
                continue
            proposal, error = briefing_agent.parse_action(step['model_reply'])
            if error or proposal['action'] != 'final_answer':
                continue
            answers += 1
            results = tool_results(record, before=step['step'])
            claims = proposal['argument'].get('claims')
            if not results or not isinstance(claims, list):
                continue
            rows = structured_answers.holding_rows(results)
            sectors = structured_answers.sector_rows(structured_answers.tool_data(results)[0])
            for i, claim in enumerate(claims):
                total += 1
                problems = structured_answers.claim_problems(i, claim, rows, sectors, results)
                if not problems:
                    passed += 1
                elif NO_FIELD.search(problems[0]):
                    no_field += 1
                else:
                    reason = ('a value the tool result contradicts' if 'the tool result gives' in problems[0]
                              else 'needs a missing value' if MISSING.search(problems[0]) else 'other')
                    rejected[reason].append('%s, answer %d: %s  ->  %s' % (
                        path.stem, answers, json.dumps(claim, ensure_ascii=False), problems[0]))
    print('   %d claims: %d pass, %d have no field the format knows, %d are rejected' % (
        total, passed, no_field, sum(len(rows) for rows in rejected.values())))
    for reason, rows in rejected.items():
        print('   %s (%d):' % (reason, len(rows)))
        for row in rows:
            print('      ' + row)


def main():
    parser = argparse.ArgumentParser(description='Recheck the briefings and claims of a saved run.')
    parser.add_argument('folder', help='a run folder with traces/, for example results/final')
    args = parser.parse_args()
    unmatched = check_numbers(args.folder)
    print()
    check_claims(args.folder)
    sys.exit(1 if unmatched else 0)


if __name__ == '__main__':
    main()
