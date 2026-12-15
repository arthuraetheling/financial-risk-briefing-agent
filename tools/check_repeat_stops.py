"""Would the mini project's retry have recovered from the stopped replies of a run?

Usage: python tools/check_repeat_stops.py results/final/traces

For every step where Ollama stopped a reply with "token repeat limit reached", this
rebuilds the exact request the model got at that step (system prompt, question, and
every reply and result before it, from the trace) and sends it again the way the mini
project's loop did: the same request with the same seed, up to three times. It prints
whether each try was stopped again. Needs Ollama.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import briefing_agent  # noqa: E402


def request_at(record, stop_step):
    make_prompt = briefing_agent.answer_mode(record['mode'])[0]
    messages = [{'role': 'system', 'content': make_prompt()},
                {'role': 'user', 'content': 'Question about the loaded portfolio: ' + record['question']}]
    for step in record['trace']:
        if step['step'] == stop_step:
            return messages
        if 'error' in step:
            messages.append({'role': 'user', 'content': 'PYTHON NOTE: ' + json.dumps(step['result'], ensure_ascii=False)})
            continue
        proposal, error = briefing_agent.parse_action(step['model_reply'])
        prefix = 'PYTHON CHECK: ' if not error and proposal['action'] == 'final_answer' else 'TOOL RESULT: '
        messages.append({'role': 'assistant', 'content': step['model_reply']})
        messages.append({'role': 'user', 'content': prefix + json.dumps(step['result'], ensure_ascii=False)})
    raise ValueError('step not found')


def main():
    briefing_agent.prepare_ollama()
    found = 0
    for path in sorted(Path(sys.argv[1]).glob('**/*.json')):
        record = json.loads(path.read_text(encoding='utf-8'))
        for error in record.get('model_errors', []):
            if 'repeat limit' not in error['error']:
                continue
            found += 1
            messages = request_at(record, error['step'])
            tries = []
            for _ in range(briefing_agent.MODEL_RETRIES + 1):
                try:
                    briefing_agent.ask_model(messages, record['seed'])
                    tries.append('reply')
                    break
                except briefing_agent.RepeatedTextError:
                    tries.append('stopped again')
            print(path.relative_to(sys.argv[1]), '| step', error['step'], '| run ended', record['status'], '|',
                  ', '.join(tries))
    print('stopped replies found:', found)


if __name__ == '__main__':
    main()
