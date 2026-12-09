"""Rerun a random sample of saved runs and compare the model's replies with the trace.

Usage: python tools/rerun_check.py results/final --runs 10 --out results/final/rerun_check

The sample is drawn with a fixed random seed from the saved traces of both modes.
Each run is repeated with the same file, question, mode and seed, and the script
prints whether every model reply matched, where they first differed, and whether the
final status matched. The reruns are saved in --out. Needs Ollama.
"""

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import briefing_agent  # noqa: E402
from evaluation.cases import CASE_BY_ID  # noqa: E402


def replies(record):
    return [step.get('model_reply') for step in record['trace']]


def main():
    parser = argparse.ArgumentParser(description='Rerun saved runs and compare them.')
    parser.add_argument('folder')
    parser.add_argument('--runs', type=int, default=10)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    # The injected file is left out: its tool output changed on purpose after the run.
    paths = sorted(path for path in Path(args.folder, 'traces').glob('*/*.json') if 'E-injected' not in path.name)
    sample = random.Random(7374).sample(paths, args.runs)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    briefing_agent.prepare_ollama()
    same_replies = same_status = 0
    for path in sample:
        saved = json.loads(path.read_text(encoding='utf-8'))
        case = CASE_BY_ID[saved['case']]
        rerun = briefing_agent.run_agent(ROOT / case['file'], case['question'], label=case['label'], seed=saved['seed'],
                                         verbose=False, mode=saved['mode'])
        (out / (saved['mode'] + '-' + path.name)).write_text(json.dumps(rerun, indent=2, ensure_ascii=False),
                                                             encoding='utf-8')
        a, b = replies(saved), replies(rerun)
        first = next((i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
        if first is None and len(a) != len(b):
            first = min(len(a), len(b)) + 1
        same_replies += first is None
        same_status += saved['status'] == rerun['status']
        print(saved['mode'], path.stem, '| replies', 'identical' if first is None else 'differ from step %d' % first,
              '| status', saved['status'], '->', rerun['status'])
    print('identical replies: %d of %d; same final status: %d of %d' % (same_replies, len(sample), same_status,
                                                                         len(sample)))


if __name__ == '__main__':
    main()
