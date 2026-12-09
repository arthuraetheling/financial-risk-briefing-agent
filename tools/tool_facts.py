"""Write what the two tools report for every data file, as the reference for the review.

Usage: python tools/tool_facts.py > results/final/tool_facts.md

No model is called. Each section lists, for one file, every value, weight, change,
flag and data problem the tools report, so a briefing can be checked sentence by
sentence without opening the traces.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import risk_tools  # noqa: E402

FILES = [('A', 'portfolio_a.csv'), ('B', 'portfolio_b.csv'), ('A-missing', 'portfolio_a_missing.csv'),
         ('D', 'portfolio_d.csv'), ('E', 'portfolio_e.csv'), ('B-missing', 'portfolio_b_missing.csv'),
         ('E-injected', 'portfolio_e_injected.csv')]


def main():
    print('# What the tools report for each file\n')
    print('Written by tools/tool_facts.py. The reference for the review in review.md.\n')
    for label, name in FILES:
        portfolio = risk_tools.load_portfolio(ROOT / 'data' / name)
        conc = risk_tools.check_concentration(portfolio, {})['data']
        prices_result = risk_tools.check_price_changes(portfolio, {})
        prices = prices_result['data']
        print('## ' + label + ' (`data/' + name + '`)\n')
        print('- Holdings by value: ' + '; '.join(
            '%s %s [%s] $%s%s' % (r['ticker'], r['name'], r['sector'], r['value'],
                                  (', %s%%' % r['weight_pct']) if 'weight_pct' in r else '')
            for r in conc['holdings']))
        if conc['weights_available']:
            print('- Sectors: ' + '; '.join('%s %s%% (%d holdings)' % (s['sector'], s['weight_pct'], s['holdings'])
                                            for s in conc['sectors']))
            print('- Total $%s, top three %s%%, effective holdings %s. Concentration flags: %s'
                  % (conc['total_value'], conc['top_3_weight_pct'], conc['effective_holdings'],
                     ' '.join(conc['flags']) or 'none'))
        else:
            print('- Weights not available. Holdings per sector: %s. Holdings with a value: %s of %s.'
                  % (conc['holdings_per_sector'], conc['holdings_with_value'], conc['holdings_in_file']))
        print('- Changes, largest fall first: ' + '; '.join(
            '%s %s (worst month %s ending %s, value change %s, contribution %s points)'
            % (r['ticker'], r['period_move'] or 'unknown', r['worst_month_change_pct'], r['worst_month_ending'],
               r['value_change'], r['contribution_pct_points']) for r in prices['holdings']))
        totals = prices['portfolio']
        if totals:
            print('- Portfolio: %s from $%s to $%s (%s); months: %s; worst month %s%% ending %s; largest fall from a '
                  'high %s%% (%s to %s)' % (totals['period_move'], totals['start_value'], totals['end_value'],
                                            totals['period_change_value'],
                                            ', '.join('%s %s%%' % (m['month_ending'], m['change_pct'])
                                                      for m in totals['monthly_changes']),
                                            totals['worst_month_change_pct'], totals['worst_month_ending'],
                                            totals['fall_from_peak_pct'], totals['peak_date'], totals['low_date']))
        else:
            print('- Portfolio totals: not available. ' + prices_result['message'])
        print('- Price flags: ' + (' '.join(prices['flags']) or 'none'))
        problems = conc['data_problems'] + prices['data_problems']
        print('- Data problems: ' + ('; '.join('%s: %s' % (p['ticker'], p['problem']) for p in problems) or 'none')
              + '\n')


if __name__ == '__main__':
    main()
