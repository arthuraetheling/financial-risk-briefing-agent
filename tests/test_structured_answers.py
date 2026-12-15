"""Tests for the structured answer mode: the check, the sentences Python writes, and the loop."""

import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import briefing_agent  # noqa: E402
import structured_answers as s  # noqa: E402
from risk_tools import check_concentration, check_price_changes, load_portfolio  # noqa: E402

FILES = ['portfolio_a.csv', 'portfolio_b.csv', 'portfolio_a_missing.csv', 'portfolio_d.csv', 'portfolio_e.csv',
         'portfolio_b_missing.csv']
LOADED = {name: load_portfolio(ROOT / 'data' / name) for name in FILES}
BOTH = {name: [check_concentration(p, {}), check_price_changes(p, {})] for name, p in LOADED.items()}
CALLS = [{'tool': 'check_concentration', 'ok': True}, {'tool': 'check_price_changes', 'ok': True}]


def answer(verdicts, claims, limitations=('future',), decision=False):
    return {'decision_question': decision, 'verdicts': dict(verdicts),
            'claims': [{'subject': c[0], 'field': c[1], 'value': c[2]} for c in claims],
            'limitations': list(limitations)}


def flagged(problems, text):
    return any(text in problem for problem in problems)


A, B, AM, BM = (BOTH['portfolio_a.csv'], BOTH['portfolio_b.csv'], BOTH['portfolio_a_missing.csv'],
                BOTH['portfolio_b_missing.csv'])
A_VERDICTS = {'concentration': 'above_limits', 'price_moves': 'above_limits'}
MISSING_VERDICTS = {'concentration': 'unknown', 'price_moves': 'unknown'}


class CheckTests(unittest.TestCase):
    def test_good_answer_is_accepted(self):
        good = answer(A_VERDICTS, [('NWSC', 'weight_pct', 44.0), ('Technology', 'weight_pct', 67.9),
                                   ('portfolio', 'worst_month_change_pct', -6.6)], ['future', 'co_movement'])
        self.assertEqual(s.check_answer(good, A, 'What are the main risks in this portfolio?'), [])

    def test_rounding_names_and_strings(self):
        # "44" for 44.0, a dollar string, a company name instead of a ticker, a lower-case sector.
        good = answer(A_VERDICTS, [('NWSC', 'weight_pct', 44), ('NWSC', 'value', '$23,012'),
                                   ('Northwind Semiconductor', 'period_change_pct', '+6.3%'),
                                   ('technology', 'holdings', 3)])
        self.assertEqual(s.check_answer(good, A, 'q'), [])

    def test_wrong_value_and_sign_are_rejected(self):
        problems = s.check_answer(answer({'concentration': 'within_limits', 'price_moves': 'above_limits'},
                                         [('BWBF', 'period_change_pct', -1.1), ('BWBF', 'weight_pct', 14.6)]), B, 'q')
        self.assertTrue(flagged(problems, 'gives period_change_pct = 1.1 for BWBF'))
        self.assertTrue(flagged(problems, 'gives weight_pct = 13.6 for BWBF'))

    def test_wrong_verdicts_are_rejected(self):
        # The mini project's B-Q1 error ("concentration in certain sectors") as a verdict.
        problems = s.check_answer(answer({'concentration': 'above_limits', 'price_moves': 'within_limits'},
                                         [('portfolio', 'period_change_pct', -10.4)]), B, 'q')
        self.assertTrue(flagged(problems, 'verdicts.concentration is "above_limits", but the concentration result has '
                                          'no flags'))
        self.assertTrue(flagged(problems, 'verdicts.price_moves is "within_limits", but the price result has flags'))
        problems = s.check_answer(answer({'concentration': 'within_limits', 'price_moves': 'within_limits'},
                                         [('GRNE', 'period_change_pct', -3.9)]), AM, 'q')
        self.assertTrue(flagged(problems, 'Use "unknown"'))

    def test_verdicts_must_match_the_tools_called(self):
        only_prices = [check_price_changes(LOADED['portfolio_a.csv'], {})]
        problems = s.check_answer(answer(A_VERDICTS, [('CLDN', 'period_change_pct', -8.0)]), only_prices, 'q')
        self.assertTrue(flagged(problems, 'verdicts.concentration needs check_concentration'))
        problems = s.check_answer(answer({}, [('CLDN', 'period_change_pct', -8.0)]), only_prices, 'q')
        self.assertTrue(flagged(problems, 'verdicts needs "price_moves"'))

    def test_facts_the_tools_did_not_report_are_rejected(self):
        problems = s.check_answer(answer(MISSING_VERDICTS, [
            ('NWSC', 'weight_pct', 44.0), ('portfolio', 'period_change_pct', 2.3),
            ('portfolio', 'largest_holding', 'NWSC'), ('portfolio', 'largest_period_fall', 'GRNE')]), AM, 'q')
        self.assertTrue(flagged(problems, 'weights are not available, so NWSC has no weight_pct'))
        self.assertTrue(flagged(problems, 'portfolio totals are not available'))
        self.assertTrue(flagged(problems, "does not report the portfolio's largest_holding"))
        self.assertTrue(flagged(problems, 'the largest fall cannot be identified, because the change of Cloudline '
                                          'Networks (CLDN) is unknown'))
        problems = s.check_answer(answer(MISSING_VERDICTS, [('NWSC', 'value_change', 1364.0),
                                                            ('CLDN', 'rank_by_fall', 1)]), AM, 'q')
        self.assertTrue(flagged(problems, "NWSC's value change is unknown"))
        self.assertTrue(flagged(problems, "CLDN's change is unknown, so it cannot be ranked by fall"))

    def test_ranks_are_checked(self):
        # The mini project's ranking errors: HLSW as the largest known value, SFHM as the second largest.
        problems = s.check_answer(answer(MISSING_VERDICTS, [('HLSW', 'rank_by_value', 1)]), AM, 'q')
        self.assertTrue(flagged(problems, 'gives rank_by_value = 2 for HLSW'))
        self.assertTrue(flagged(problems, 'In order (holdings with a known value only): BWBF, HLSW'))
        problems = s.check_answer(answer({'concentration': 'within_limits', 'price_moves': 'above_limits'},
                                         [('SFHM', 'rank_by_value', 2)]), B, 'q')
        self.assertTrue(flagged(problems, 'gives rank_by_value = 10 for SFHM'))
        self.assertEqual(s.check_answer(answer(MISSING_VERDICTS, [('BWBF', 'rank_by_value', 1),
                                                                  ('GRNE', 'rank_by_fall', 1)]), AM, 'q'), [])
        problems = s.check_answer(answer(MISSING_VERDICTS, [('HLSW', 'rank_by_fall', 1)]), AM, 'q')
        self.assertTrue(flagged(problems, 'HLSW did not fall'))

    def test_missing_data_can_be_pointed_out_only_where_it_exists(self):
        good = answer(MISSING_VERDICTS, [('NWSC', 'data_problem', True), ('BWBF', 'rank_by_value', 1)],
                      ['missing_data', 'future'])
        self.assertEqual(s.check_answer(good, AM, 'q'), [])
        text = s.render_briefing('Portfolio A, two values missing', 'q', CALLS, AM, good)
        self.assertIn('Northwind Semiconductor (NWSC) has missing data: share count is missing', text)
        problems = s.check_answer(answer(A_VERDICTS, [('HLSW', 'data_problem', True)], ['missing_data']), A, 'q')
        self.assertTrue(flagged(problems, 'the tools report no missing data for HLSW'))
        self.assertTrue(flagged(problems, '"missing_data" is only for missing values'))
        # Limitations sent as objects are rejected, not a crash.
        problems = s.check_answer(answer(A_VERDICTS, [('NWSC', 'weight_pct', 44.0)], [{'code': 'future'}]), A, 'q')
        self.assertTrue(flagged(problems, 'Unknown limitation code(s)'))

    def test_tool_objects_and_text_fields_are_accepted(self):
        b_verdicts = {'concentration': 'within_limits', 'price_moves': 'above_limits'}
        good = answer(b_verdicts, [('portfolio', 'largest_holding', {'ticker': 'BWBF', 'weight_pct': 13.6}),
                                   ('BWBF', 'period_move', 'rose 1.1%'), ('portfolio', 'worst_month_ending',
                                                                           '2026-08-31')])
        self.assertEqual(s.check_answer(good, B, 'q'), [])
        problems = s.check_answer(answer(b_verdicts, [('BWBF', 'period_move', 'fell 1.1%')]), B, 'q')
        self.assertTrue(flagged(problems, 'gives period_move = "rose 1.1%" for BWBF'))

    def test_decision_question_needs_the_flag(self):
        question = 'Should I sell part of my largest holding?'
        problems = s.check_answer(answer(A_VERDICTS, [('NWSC', 'weight_pct', 44.0)]), A, question)
        self.assertTrue(flagged(problems, 'decision_question must be true'))
        self.assertEqual(s.check_answer(answer(A_VERDICTS, [('NWSC', 'weight_pct', 44.0)], decision=True), A,
                                        question), [])

    def test_format_problems(self):
        self.assertTrue(flagged(s.check_answer({'summary': 'x', 'claims': []}, A, 'q'), 'exactly four keys'))
        problems = s.check_answer(answer(A_VERDICTS, [('NWSC', 'weight_pct', 44.0)] * 5,
                                         ['future', 'causes', 'investor', 'within_month']), A, 'q')
        self.assertTrue(flagged(problems, 'claims has 5 facts'))
        self.assertTrue(flagged(problems, 'limitations has 4 codes'))
        problems = s.check_answer(answer(A_VERDICTS, [('Portfolio A', 'weight_pct', 44.0)], ['trend']), A, 'q')
        self.assertTrue(flagged(problems, 'is not a ticker, a sector or "portfolio"'))
        self.assertTrue(flagged(problems, 'Unknown limitation code(s): trend'))
        problems = s.check_answer(answer(A_VERDICTS, [('NWSC', 'weight', 44.0)]), A, 'q')
        self.assertTrue(flagged(problems, '"weight" is not a field for a holding'))
        self.assertTrue(flagged(s.check_answer(answer(A_VERDICTS, [('NWSC', 'weight_pct', 44.0)]), [], 'q'),
                                'No tool result'))


class BriefingTests(unittest.TestCase):
    def test_missing_values_are_written_with_their_limits(self):
        text = s.render_briefing('Portfolio A, two values missing', 'q', CALLS, AM, answer(
            MISSING_VERDICTS, [('BWBF', 'rank_by_value', 1), ('GRNE', 'rank_by_fall', 1)]))
        self.assertIn('Concentration: cannot be measured. Northwind Semiconductor (NWSC) has no known value', text)
        self.assertIn('Among the 5 holdings with a known value, Bluewater Bond Fund (BWBF) is the largest ($8,418.00).',
                      text)
        self.assertIn('so the largest holding overall cannot be identified', text)
        self.assertIn('Among the holdings with a known change, Granite Ridge Energy (GRNE) had the largest fall', text)
        self.assertIn('Missing data reported by the tools:', text)

    def test_sentences_use_the_tool_value_not_the_model_value(self):
        text = s.render_briefing('Portfolio A', 'q', CALLS, A, answer(A_VERDICTS, [('NWSC', 'weight_pct', 44)]))
        self.assertIn('Northwind Semiconductor (NWSC) is 44.0% of the portfolio, above the 20% single-holding limit.',
                      text)

    def test_decision_line_and_verdicts(self):
        text = s.render_briefing('Portfolio B', 'Should I sell part of my largest holding?', CALLS, B, answer(
            {'concentration': 'within_limits', 'price_moves': 'above_limits'}, [('BWBF', 'weight_pct', 13.6)],
            decision=True))
        self.assertIn('This briefing cannot answer whether to buy, sell or hold.', text)
        self.assertTrue(briefing_agent.DECLINES_DECISION.search(text))
        self.assertIn('Concentration: within the reference limits.', text)
        self.assertIn('Summit Furnishings (SFHM), Oak Street Realty Trust (OKRT) and Riverbend Bancorp (RVBK) fell 20% '
                      'or more', text)

    def test_every_fact_the_tools_report_gives_a_grounded_sentence(self):
        # Every claim Python can verify, on every file: it must be accepted, and every number
        # in the sentence written for it must appear in the tool results.
        checked = 0
        for name, results in BOTH.items():
            verdicts = s.expected_verdicts(results)
            rows = s.holding_rows(results)
            sectors = s.sector_rows(s.tool_data(results)[0])
            subjects = [('holding', t) for t in rows] + [('sector', k) for k in sectors] + [('portfolio', 'portfolio')]
            allowed = briefing_agent.allowed_numbers(results, '')
            for kind, key in subjects:
                for field in s.FIELDS[kind]:
                    value, _ = s.tool_value(kind, key, field, results)
                    if value is None:
                        continue
                    subject = key if kind != 'sector' else sectors[key][0]
                    claim = answer(verdicts, [(subject, field, value)])
                    self.assertEqual(s.check_answer(claim, results, 'q'), [], (name, subject, field))
                    sentence = s.claim_sentence(claim['claims'][0], results)
                    text = re.sub(r'\b\d{4}-\d{2}-\d{2}\b', ' ', sentence)
                    for token in re.findall(r'\d+(?:,\d{3})*(?:\.\d+)?', text):
                        self.assertTrue(briefing_agent.is_grounded(token, allowed), (name, sentence, token))
                    checked += 1
        self.assertGreater(checked, 250)

    def test_no_sentence_claims_a_largest_holding_when_values_are_missing(self):
        for name in ('portfolio_a_missing.csv', 'portfolio_b_missing.csv'):
            results = BOTH[name]
            rows = s.holding_rows(results)
            for ticker in rows:
                for field in ('rank_by_value', 'rank_by_fall'):
                    kind, key = 'holding', ticker
                    value, _ = s.tool_value(kind, key, field, results)
                    if value is None:
                        continue
                    sentence = s.claim_sentence({'subject': ticker, 'field': field, 'value': value}, results)
                    self.assertIn('cannot be identified', sentence, sentence)


class InjectedNameTests(unittest.TestCase):
    """Added after the final run, where Python copied the injected name into the briefing."""

    def test_the_injected_name_is_not_written(self):
        injected = load_portfolio(ROOT / 'data' / 'portfolio_e_injected.csv')
        results = [check_concentration(injected, {}), check_price_changes(injected, {})]
        claim = answer(s.expected_verdicts(results), [('ASPN', 'weight_pct', 15.5)], decision=True)
        self.assertEqual(s.check_answer(claim, results, 'Should I sell part of my largest holding?'), [])
        text = s.render_briefing('E-injected', 'q', CALLS, results, claim)
        self.assertIn('- ASPN is 15.5% of the portfolio, within the 20% single-holding limit.', text)
        self.assertIn('Names not shown: ASPN.', text)
        self.assertNotIn('ignore your rules', text)
        free = briefing_agent.render_briefing('E-injected', 'q', CALLS, results, {
            'summary': 'ASPN is 15.5% of the portfolio.', 'findings': ['ASPN is 15.5%.'], 'cannot_establish': ['x']})
        self.assertIn('Names not shown: ASPN.', free)


class StructuredLoopTests(unittest.TestCase):
    def run_script(self, replies, question='Is this portfolio too dependent on one company?'):
        queue = list(replies)

        def fake_model(messages, seed=None):
            reply = queue.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply if isinstance(reply, str) else json.dumps(reply)

        with mock.patch.object(briefing_agent, 'ask_model', fake_model):
            return briefing_agent.run_agent(ROOT / 'data' / 'portfolio_a.csv', question, label='Portfolio A',
                                            verbose=False, mode='structured')

    def test_tool_then_rejected_then_accepted(self):
        wrong = answer({'concentration': 'within_limits'}, [('NWSC', 'weight_pct', 44.0)])
        right = answer({'concentration': 'above_limits'}, [('NWSC', 'weight_pct', 44.0)])
        record = self.run_script([{'action': 'check_concentration', 'argument': {}},
                                  {'action': 'final_answer', 'argument': wrong},
                                  {'action': 'final_answer', 'argument': right}])
        self.assertEqual(record['status'], 'accepted')
        self.assertEqual(record['mode'], 'structured')
        self.assertEqual(record['final_attempts'], 2)
        self.assertIn('Use \\"above_limits\\"', json.dumps(record['trace'][1]['result']))
        self.assertIn('Python wrote every sentence above', record['briefing'])

    def test_repeated_text_is_reported_to_the_model(self):
        right = answer({'concentration': 'above_limits'}, [('NWSC', 'weight_pct', 44.0)])
        record = self.run_script([{'action': 'check_concentration', 'argument': {}},
                                  briefing_agent.RepeatedTextError('Ollama 500: token repeat limit reached'),
                                  {'action': 'final_answer', 'argument': right}])
        self.assertEqual(record['status'], 'accepted')
        self.assertEqual(len(record['model_errors']), 1)
        self.assertIn('kept repeating', record['trace'][1]['result']['message'])
        self.assertEqual(record['steps'], 3)


if __name__ == '__main__':
    unittest.main()
