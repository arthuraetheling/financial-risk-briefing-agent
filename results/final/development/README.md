# Development runs of the structured mode

These runs are not in the results. They were made while the structured mode was
written, only on the 15 dev cases (the mini project's questions on A, B and A-missing),
each with one seed outside the reported seeds. The test cases were not run until the
code was frozen. The code changed between rounds, so `tools/show_run.py` shows these
traces as they were, but rerunning the checks on them uses the current code.

| Round | Seed | Runs | Accepted | First answer accepted | Problems sent back, by kind |
|---|---|---|---|---|---|
| 1 | 901 | 5 | 4 (1 model error) | 0 | format 6, wrong verdict 2 |
| 2 | 902 | 15 | 14 | 0 | format 25, wrong verdict 5, claim needs missing data 3, wrong value 2 |
| 3 | 903 | 15 | 14 | 6 | format 17, claim needs missing data 8, wrong verdict 4, repeated answer 2, wrong value 1 |
| 4 | 904 | 15 | 15 | 4 | format 16, wrong verdict 4, wrong value 2, repeated answer 1 |

What changed after each round:

1. **After round 1.**
   - The model error was Ollama stopping a reply with `prediction aborted, token
     repeat limit reached`. The model had listed eight claims, broken the JSON and
     then repeated itself. With a fixed seed the same request loops the same way,
     so the mini project's retry (wait 5 seconds, ask again) could not recover. The
     loop now tells the model that its reply was stopped and why, which changes the
     context. Other model errors are retried as before. This applies to both modes.
   - Every first answer listed all seven limitation codes. The prompt now says
     "one to three of these codes (not all of them)".
   - The verdict line for missing weights now says that the largest holding is
     unknown too. A-missing-Q2 had been accepted without saying so.
2. **After round 2.** Format was still the main problem: five to seven limitation
   codes again, and claims on fields the tools report but the first version did not
   accept (`largest_holding`, `largest_sector`, `holdings_with_value`). Claims can now
   use any field the tools report, under the tools' own names, plus two ranks. The
   limitation codes are listed one per line with "at most three".
3. **After round 3.** No first answer had too many limitation codes. The rejected run
   (A-missing-Q3) shows a gap in the format: the model kept trying to say that NWSC's
   value and CLDN's change were missing (as `value`, `problem` or `data_problems`),
   and there was no field for that. The free-text mode requires an answer to name a
   holding with missing data, so the structured mode now has a `data_problem` claim
   (accepted only for a holding the tools list in `data_problems`) and a
   `missing_data` limitation (accepted only when a tool reported missing data). The
   tools' text fields (`period_move`, `worst_month_ending`, ...) are accepted too.
4. **After round 4.** All 15 runs accepted. `largest_holding` copied as the tool's
   whole object (`{"ticker": "BWBF", "weight_pct": 13.6}`) is now read as its ticker.
   The code was then frozen for the reported run.

The "wrong verdict" problems were the same mistake in every round: the model said
`price_moves` was `within_limits` for Portfolio A, where no holding fell 20% but the
portfolio fell more than 5% in two months, or for A-missing, where the price result
reports missing data. The check sent all of them back. I did not change the prompt for
this, since it is a mistake about the data rather than about the format.
