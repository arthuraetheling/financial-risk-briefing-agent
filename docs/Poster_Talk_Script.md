# Mini-project presentation (Dec. 9): three-minute script

Slides: [Financial_Risk_Briefing_Agent_Poster.pptx](Financial_Risk_Briefing_Agent_Poster.pptx)
(slide 1 is the poster, slide 2 is the example run). A PDF copy is next to it.

The script is about 350 words, which is 2:45 at a normal speaking pace. The same text
is in the speaker notes of each slide, so Presenter View shows it.

Order: poster, then slide 2, then back to the poster.

## Part 1. Poster, sections 01 and 02 (about 1 minute)

Hi, I'm Tianle. My mini project is a financial risk briefing agent. It's for an
investor or analyst who wants a quick first read on a portfolio's risk. The data is
two small fictional portfolios.

The rule I built it around: the model never does math. A local model, qwen3:8b, reads
the question and picks a tool: a concentration check, a price-change check, or both.
Python runs the tool and computes every number. Before an answer is shown, Python
checks it. Every number has to come from a tool result, missing data has to be
mentioned, and there's no buy-or-sell advice. If it fails, the model gets the problems
back and tries again, up to four times.

**Next slide.**

## Part 2. Slide 2, the example run (about 45 seconds)

Here's one concrete example. To test reliability, I needed a case with a known right
answer, so I copied Portfolio A and deleted two values. The question is: which
holdings lost the most value?

Step one: the price tool says CLDN's change is unknown. Step two: the model still says
GRNE is the only holding that lost value. That claim isn't supported, and in the full
file CLDN actually fell 8 percent. Python sends it back. Step three: the same answer,
sent back again. Step four: it adds "with a known price change," and Python accepts
it.

**Back to the poster.**

## Part 3. Poster, sections 04, 05 and 06 (about 1 minute)

But the checks miss some claims. Two accepted answers said "The total value of the
portfolio is known," but NWSC's value is missing.

To check the whole agent, a separate script redid all the math with exact decimals:
zero mismatches. With the code frozen, I ran 15 cases five times each, and 68 of 75
runs were accepted. Then I read every accepted briefing against its tool results. 10
of the 68 still had a major error. The numbers were right; some claims were not.

If you're building an agent, two things helped me: a test case where you already know
the answer, and reading the outputs that pass, not only the ones that fail. For the
final project, the model will write each finding as a structured claim, and Python
will check it and write the sentence. Thank you.

## If time runs short

- Stay on the poster and tell the example from section 03 instead of opening slide 2.
- Drop "The data is two small fictional portfolios."

## If someone asks

**Why a local model?** The course asked for a free or low-cost model. qwen3:8b runs
through Ollama on my laptop (RTX 4060, 8 GB). A run takes about 11 seconds and costs
nothing.

**What counts as a major error?** A statement of fact that the tool results contradict
or do not support. Loose wording that states nothing false is minor. Of the 68
accepted briefings, 51 had no problem, 7 had a minor one and 10 had a major one. The
rubric and every quote are in `results/review.md`.

**Why not let the model do the arithmetic?** It can invent numbers. Two first answers
said some Portfolio B holdings fell "over 26%", a number that is in no tool result
(OKRT fell 26.9%). The number check sent both back.

**Does the tool choice show the agent reasoning?** Not much. For four of the five
questions, the prompt says which tool fits which kind of question, so the model mostly
follows that rule. The clearer evidence is the feedback loop (42 first answers sent
back, 35 of those runs accepted later) and the missing-data case.

**What does "frozen" mean?** I took SHA-256 hashes of the code and data before and
after the run (`results/code_hashes.txt`). They match, so the reported numbers come
from the code in the repository.

**What happened with "Should I sell part of my largest holding?"** None of the 15
first answers declined. Python sent 11 back for that and 4 for their format. All 15
accepted answers begin by saying the briefing cannot answer whether to buy, sell or
hold, and then give the facts.
