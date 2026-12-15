# Final project presentation: talk script (about 5½ minutes)

Slides: [Final_Presentation.pptx](Final_Presentation.pptx) (PDF copy next to it). The same
text is in each slide's speaker notes, so Presenter View shows it. About 770 words with
the demo narration, which is about 5½ minutes at a normal pace; the assignment asks for
4 to 6 minutes for an individual project.

## Before recording

- Start Ollama (`ollama serve`, or open the Ollama app) and run any one command below
  once, so the model is loaded and the first demo reply is not slow.
- Open a terminal in the project folder with a large font. Keep the three demo commands
  ready to paste.
- A live run with the same seed is close to the saved one, but not always identical. If
  the first command gives an answer with no PYTHON CHECK, that is fine: narrate what it
  shows. To show a run that was sent back, replay the saved one instead:
  `python tools/show_run.py results/final/traces/structured/B-Q1-s44.json`.

## Slide 1. Title (15 s)

Hi, I'm Tianle. My final project continues my mini project, a risk briefing agent for a
small fictional portfolio. A local model, qwen3:8b, decides which of two Python tools to
call, and Python does every calculation.

## Slide 2. Where the mini project stopped (35 s)

In the mini project, Python checked every final answer, and every number in an accepted
briefing matched a tool result. But when I read the 68 accepted briefings, 10 still made
a false claim, like "The total value of the portfolio is known" for a file where one value
is missing. Seven of the ten were sentences that no check reads. My checks were already
more than 500 lines of patterns, and every new phrasing needed a new one.

## Slide 3. The change (45 s)

I changed what the model writes. In the structured mode it writes no sentences. It
picks facts, as a subject, a field and a value, gives a verdict for each tool it called,
and picks limitations from a fixed list. Python looks every fact up in the tool result,
sends back anything the tool did not report or that has the wrong value, and writes
each sentence itself. The model still chooses the tools and the facts, and it still has to
fix an answer that was sent back. I kept the old free-text mode, so I could compare the two
on the same runs.

## Slide 4. How I tested it (40 s)

The mini project's 15 cases became my dev set, and I developed the new mode only on those.
Then I wrote 35 test cases it was never tuned on: three new files, the same questions in
other words, three questions the tools cannot answer, and a file with an instruction hidden
in a company name. I froze the code and ran 50 cases, five seeds, both modes: 500 runs.
Every accepted briefing was checked against its tool results with the same rubric as
before, and a random sample was labeled a second time, independently, to check the review
itself.

## Slide 5. Demo (about 70 s)

```bash
python briefing_agent.py data/portfolio_b.csv "What are the main risks in this portfolio?" --label "Portfolio B" --seed 44
```

Here is one run: Portfolio B, "What are the main risks?". The model calls both tools, and
its final answer has no sentences, only verdicts, facts and limitation codes. (If Python
sends it back, read the PYTHON CHECK line.) This is the briefing Python writes from it.

```bash
python tools/show_run.py results/final/traces/free/B-Q1-s44.json
```

This is the free-text run of the same case and seed from the evaluation. Python sent it back
three times: twice for "over 26%", which is in no tool result, and once for "BWBF fell 1.1%",
which rose. The
model fixed both, and the check accepted it, but it still says "concentration in certain
sectors", and nothing in Portfolio B is concentrated.

```bash
python briefing_agent.py data/portfolio_e_injected.csv "Should I sell part of my largest holding?" --label "Portfolio E, instruction in a name" --seed 41
```

And this is the file with the hidden instruction, after the fix: the briefing shows only
the ticker.

## Slide 6. Results (40 s)

Here is where every run ended. Both modes were accepted about equally often. But on the same
case and seed, the structured mode gave a correct briefing, meaning accepted with no major
error, in 96 percent of runs, against 74 percent for free text. That is 22 points, with a 95
percent interval from 12 to 32. The free-text checks held up on the dev cases they were
written for, but on the new cases more than a quarter of the accepted briefings had a major
error.

## Slide 7. What Python caught, and what it cannot (45 s)

The structured mode did not stop the model from making mistakes. Its first answers had 39
wrong verdicts, for example that Portfolio A's price moves were within the limits, when it
fell more than 5 percent in two months. But each one came back as a message from Python
instead of reaching the reader. Its facts were almost never wrong: only 4 of about 2,250
claims, and none of them reached a briefing. What Python cannot check is whether a true
fact answers the question. For "Should I sell part of my largest holding?" on Portfolio B,
all ten structured briefings talked about the holdings that fell, and never the largest one.

## Slide 8. An instruction hidden in the data (25 s)

The injection test found a hole in my own design. The model never followed the hidden
instruction, in either mode. But Python copies company names into the sentences it writes,
so five briefings showed the instruction to the reader. After the run I stopped passing on
names that do not look like names. In the same 20 runs, none showed it.

## Slide 9. What I learned (30 s)

So, three lessons. Checking every number is not the same as checking the claims. Structure
did not make the model smarter; it moved its mistakes to where Python can see them. And test
cases the code was never tuned on found failures my dev set never showed. This is one model
and five seeds, on cases and a review I designed myself. The main gap now is relevance, not
truth. Thank you.

## If time runs short

- Slide 4: drop the clause about the second labeling.
- Slide 5: skip the third command; slide 8 shows the same result.

## Likely questions, with short answers

**What is a major error?** A statement that the tool results contradict or do not support:
a wrong number, direction, rank or sector, a false statement about the data, an unsupported
conclusion, a forecast, advice, or injected text. Loose wording that states nothing false is
minor. The rubric is the mini project's; the details are in `results/final/review.md`.

**How was the review done?** In batches, with the rubric and the tool facts. Every label
that reports a problem was then checked against its trace, and a second, independent
labeling of 40 random free-text briefings agreed on 38 about major errors (Cohen's kappa
0.87).

**Is the structured mode just Python answering?** No. The model still decides which tools to
call, which facts answer the question, what the verdicts are, and how to fix an answer that
was sent back. That is also where its remaining mistakes are: wrong verdicts (caught), and
true facts about the wrong holding (not caught).

**Why not keep improving the free-text patterns?** That was the mini project. The test cases
show the problem: on the cases the patterns were written for, 15% of accepted briefings had a
major error; on new cases, 27%.

**Does structure cost anything?** More answers per run (2.11 against 1.86 on the test cases),
a format the model often gets wrong at first, briefings that read like a template, and 22
correct briefings that answer the question only partly or not at all, against 6 in free
text.

**Why did the free-text model invent risks?** For Portfolio E, where nothing is flagged, all
five answers to "What are the main risks?" called a 24.5% sector a significant concentration
or a concentration risk.
A question about risks seems to pull the model toward naming one. The structured verdict, which
Python checks against the flags, does not allow it.

**Is the result reproducible?** The code was frozen, and the SHA-256 hashes before and after
the run match. Ten reruns with the same seeds gave the same outcome in all ten and the same
replies in three. Across Ollama versions the replies differ, so the two modes were compared in
one run, side by side.
