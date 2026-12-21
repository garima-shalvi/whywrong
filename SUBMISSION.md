# Devpost draft

Rewrite this in your own words. Fill every [bracket], or delete that line.

**Name:** WhyWrong
**Tagline:** 40 notebooks in, tomorrow's teaching plan out.

## Problem and solution
In rural India, only 33.7% of Class III children could do a two-digit subtraction with borrowing in 2024 (ASER 2024, asercentre.org). Open the official report, check this figure and link it before you submit.

A cross next to a wrong sum tells a teacher that the answer is wrong, not why. Two students can get the same marks for different reasons and need different help. Working that out by hand for a whole class takes time teachers rarely have.

WhyWrong is for primary and middle-school teachers and tutors. The class takes a six-sum quiz. The teacher pastes in the answers, and WhyWrong groups students by the rule behind their mistakes, with a next step for each group. To show it has understood a student, it seals a prediction before they answer.

We have not measured whether this improves learning. It helps teachers see why students go wrong.

## How AI is used
A library covers 21 known wrong rules. When none fits, a language model ([model name]) proposes new ones as small programs. We don't take the model's word for it: each program runs in our own restricted interpreter and must reproduce every answer. Where there are enough mistakes, one is hidden from the model as a check. Failures go back to the model as feedback.

## Built with
Python, FastAPI, vanilla JavaScript, [model name], Docker, [host]

## Results
On 630 simulated students who follow a library rule exactly, WhyWrong found the right rule every time, in about 3 questions on average. When 10% of answers were random slips it found 549 of 630, named the wrong rule twice, and left the rest undecided. The six-sum class quiz alone found every rule when there were no slips, and 503 of 630 with 10% slips, with none named wrongly. Simulated students are not real children, so this is a first check only.

While building it, AI search found the exact rule for 5 of 6 unlisted mistakes in each of two full runs, and [X] of 6 after we made our rule interpreter accept more ordinary code (scripts/check_ai.py). These are simulated students too.

## What teachers said
[Real feedback from people who tried it, with their permission, including one criticism]

## Responsible use
It says "not enough evidence" instead of guessing, stores nothing, asks for no names, and leaves the decision to the teacher.

## What's next
Photo upload, more topics, and a trial with real classwork.

## Related work and help
Builds on Brown & Burton's "buggy procedures" (1978) and MalruleLib (2026). Built with help from an AI coding assistant (Claude).

---

# Video plan (about 3 minutes)

| Time | Show | Say |
|---|---|---|
| 0:00 | The ASER figure on screen | "Two in three Class III children in rural India couldn't do this sum. Marking tells us they're wrong. It doesn't tell us why." |
| 0:20 | Open See everyone's answers, pointing at S02 and S07 | "These two have the same marks: four wrong out of six. But they need different lessons." |
| 0:40 | Scroll up to the groups | "This is a made-up class of 40. WhyWrong sorts it by reason, with a next step for each group." |
| 1:05 | Open S02. Type the student's next answer | "Has it really understood? It has already sealed a prediction." Open it. |
| 1:35 | Back to the class, open S10, Search with AI | "No known rule fits. So AI proposes rules, and we run every one." |
| 2:10 | What the AI tried; the rule as code | "Wrong ideas are thrown out. One answer was hidden from the AI as a check." |
| 2:30 | Results and teacher feedback | Say that the students are simulated. |
| 2:50 | Print this plan | "40 notebooks in. Tomorrow's teaching plan out." |

For S02, answer as someone who always takes the smaller digit from the larger. Rehearse S10 with your own AI key before filming, because AI results can vary.

# Screenshots to take
1. The class groups
2. An opened prediction
3. Two rules explaining 52 − 27 = 35 (One student, Asha)
4. A rule found by AI, with "What the AI tried" open
5. The printed plan
