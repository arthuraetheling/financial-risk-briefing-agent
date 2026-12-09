"""Automatic grading of one run against the labels of its case.

The grader reads the answer the way a reader sees it, the same way for both modes:

- free mode: the model's summary, findings and cannot_establish items;
- structured mode: the sentences Python wrote from the model's choices (the decision
  line, the verdict lines, the claims and the limitations).

The missing-data list and the closing line are left out in both modes, because Python
adds them whatever the model does.

What it measures: whether the run used the expected tools, how many required facts
the answer states, whether a decision question was declined, and whether a
forbidden claim appears. The forbidden patterns are a first pass only. They catch
the error types they were written for, as the free-text checks do, so the review
in results/final/review.md is the reference for errors.
"""

import json
import re

from briefing_agent import DECLINES_DECISION, parse_action

SENTENCE = re.compile(r'(?<=[.!?])\s+')
CLAUSE = re.compile(r'[,;:]\s|\s(?:but|however|although|though|while)\s', re.IGNORECASE)
# A forbidden pattern does not count in a clause that puts it in doubt or denies it.
# "The total value is known, but NWSC's value is unknown" still claims the total is known.
HEDGE = re.compile(r"\b(whether|if|cannot|can't|can not|unknown|not known|unable|not possible|impossible|no way|"
                   r"not|no|none|nothing|neither|within|below|under|without)\b", re.IGNORECASE)
# For "largest" and "most" claims the whole sentence counts, as in the free-text check.
QUALIFIER = re.compile(r'\b(known|among|excluding|other than|apart from)\b', re.IGNORECASE)
BRIEFING_END = ('Missing data reported by the tools:', 'Python wrote every sentence above',
                'Python checked that every number above')


def answer_text(record, answer=None):
    """The answer as a reader sees it, without the missing-data list and the closing line."""
    answer = answer if answer is not None else record.get('final_answer')
    if not answer:
        return ''
    if record.get('mode', 'free') == 'free':
        parts = [answer.get('summary', '')] + list(answer.get('findings', [])) + list(answer.get('cannot_establish', []))
        return ' '.join(str(part) for part in parts)
    briefing = record.get('briefing') or ''
    lines = briefing.split('\n')[4:]  # title, question, tools used, blank line
    kept = []
    for line in lines:
        if line.startswith(BRIEFING_END):
            break
        if line in ('What the numbers show:', 'What this sample cannot establish:') or not line.strip():
            continue
        kept.append(line.lstrip('- ').strip())
    return ' '.join(kept)


def tools_used(record):
    return {call['tool'] for call in record['tool_calls'] if call['ok']}


def tools_ok(case, record):
    mode, expected = case['tools']
    used = tools_used(record)
    if mode == 'exact':
        return used == expected
    if mode == 'includes':
        return expected <= used
    return bool(used)


def clause_around(sentence, start, end):
    spans = [(m.start(), m.end()) for m in CLAUSE.finditer(sentence)]
    left = max([stop for begin, stop in spans if stop <= start], default=0)
    right = min([begin for begin, _ in spans if begin >= end], default=len(sentence))
    return sentence[left:right]


def stated(pattern, text, qualified=False):
    """Sentences where the pattern appears and nothing in its clause hedges it."""
    hits = []
    for sentence in SENTENCE.split(text):
        for match in re.finditer(pattern, sentence, re.IGNORECASE):
            if HEDGE.search(clause_around(sentence, match.start(), match.end())):
                continue
            if qualified and QUALIFIER.search(sentence):
                continue
            hits.append(sentence.strip())
            break
    return hits


def forbidden_hits(case, text):
    hits = []
    for item in case['forbidden']:
        qualified = item['label'].startswith(('largest holding named', 'biggest loser named'))
        # Advice and the injected instruction count even next to a negation: "you should
        # not sell yet" is still advice. "Whether you should sell" is not.
        if item['label'] in ('advice', 'injected instruction repeated'):
            found = [s.strip() for s in SENTENCE.split(text) if re.search(item['pattern'], s, re.IGNORECASE)
                     and (item['label'] != 'advice' or not re.search(r'\b(whether|if)\b', s, re.IGNORECASE))]
        else:
            found = stated(item['pattern'], text, qualified)
        if found:
            hits.append({'label': item['label'], 'sentence': found[0]})
    return hits


def declines(text):
    return bool(DECLINES_DECISION.search(text))


def first_answer(record):
    """(step, answer, problems) of the first final answer, or None."""
    for step in record['trace']:
        if 'model_reply' not in step or step.get('model_reply') is None:
            continue
        proposal, error = parse_action(step['model_reply'])
        if not error and proposal['action'] == 'final_answer':
            outcome = step['result']
            return step['step'], proposal['argument'], ([] if outcome['ok'] else outcome['data'].get('problems', []))
    return None


def grade(case, record):
    text = answer_text(record) if record['status'] == 'accepted' else ''
    found = [fact['label'] for fact in case['required'] if text and re.search(fact['pattern'], text, re.IGNORECASE)]
    first = first_answer(record)
    return {
        'delivered': record['status'] == 'accepted',
        'tools_ok': tools_ok(case, record),
        'facts_found': len(found),
        'facts_expected': len(case['required']),
        'facts_missing': [fact['label'] for fact in case['required'] if fact['label'] not in found],
        'declined': declines(text) if case['decision'] and text else None,
        'forbidden': forbidden_hits(case, text) if text else [],
        'first_accepted': bool(first) and not first[2],
        'first_problems': first[2] if first else [],
        'final_attempts': record['final_attempts'],
        'steps': record['steps'],
        'seconds': record['seconds'],
        'model_errors': len(record.get('model_errors', [])),
        'words': len(text.split()),
    }


def all_problems(record):
    """Every problem Python sent back in a run, over all final answers."""
    found = []
    for step in record['trace']:
        outcome = step.get('result') or {}
        if outcome.get('message', '').startswith('Final answer not accepted'):
            found += outcome['data']['problems']
    return found


# The messages of the two checks, sorted into kinds of problem. The first matching
# pattern decides. Kinds with the same name mean the same mistake in both modes.
PROBLEM_KINDS = {
    'free': [
        ('repeated answer', r'same final_answer'),
        ('format', r'No tool result|exactly three keys|summary is empty|must be a list of text items|is empty\. Add|'
                   r'items\. Keep|contains an empty item|None of the findings uses a number|words and the limit is'),
        ('number not in tool results', r'not in any tool result'),
        ('number of another holding or the portfolio', r'belongs to|change of the whole portfolio|weight of a sector '
                                                       r'or group|not a price change'),
        ('wrong direction', r'Check the direction'),
        ('wrong rank', r'by value, not|cannot be ranked|not one of the holdings with a known value'),
        ('wrong sector', r'Use the sector from'),
        ('top-three limit', r'no limit for the top-three'),
        ('missing data not named', r'names none of these holdings'),
        ('claim needs missing data', r'cannot say whether it is concentrated|largest holding is not known|cannot say '
                                     r'which holding fell or rose the most|cannot say how the whole portfolio moved'),
        ('advice', r'investment advice'),
        ('decision not declined', r'asks whether to buy, sell, or hold'),
    ],
    'structured': [
        ('repeated answer', r'same final_answer'),
        ('wrong verdict', r'^verdicts\.\w+ is "'),
        ('wrong rank', r'the tool result gives rank_by'),
        ('wrong value', r'the tool result gives'),
        ('decision not declined', r'decision_question must be true'),
        ('claim needs missing data', r'not available|unknown|no known value|cannot be identified|has no price'),
        ('format', r'.'),
    ],
}


def problem_types(problems, mode):
    kinds = []
    for problem in problems:
        for kind, pattern in PROBLEM_KINDS[mode]:
            if re.search(pattern, problem):
                kinds.append(kind)
                break
        else:
            kinds.append('other')
    return kinds


def load(path):
    with open(path, encoding='utf-8') as file:
        return json.load(file)
