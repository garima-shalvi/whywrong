# WhyWrong

**See why a class gets sums wrong, not just which ones. WhyWrong finds the rule behind each student's mistakes, groups the class by what to teach next, and can predict a student's next wrong answer.**

A student writes 52 − 27 = 35. Two different wrong rules give that answer:

| Rule in the student's head | 52 − 27 | 71 − 38 |
|---|---|---|
| Take the smaller digit from the larger | 35 | **47** |
| Borrow, but never reduce the next column | 35 | **43** |

They need different help. WhyWrong finds every rule that fits, asks the question that separates them, and then seals a prediction of the student's next answer.

## Two views

**Whole class.** Give the class a six-sum quiz, then paste the answers from a spreadsheet or upload a CSV. WhyWrong groups students by the reason behind their mistakes and gives each group a next step. The plan can be printed.

```
Student, 52-27, 71-38, 403-158
S1, 35, 47, 355
S2, 25, 33, 345
```

For fractions, write sums like `1/2+1/3` and answers like `2/5`. Excel may turn 2/5 into a date, so format those cells as text first.

**One student.** Look closer at one student: separate rival explanations, search for unknown rules with AI, and test a sealed prediction.

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Open http://127.0.0.1:8000. Everything except AI search works without a key.

### Turn on AI search

Copy `.env.example` to `.env`, add your key and restart. Any service with an OpenAI-compatible chat endpoint works. Then check how well your model does:

```bash
python scripts/check_ai.py
```

## How it works

1. **Test.** Every wrong rule is a small program. WhyWrong runs each one on the student's questions and keeps only those that reproduce the answers.
2. **Separate.** If several rules fit, it picks the question with the highest information gain, so one answer rules out as many as possible.
3. **Discover.** If no known rule fits, an AI model proposes new rules as code. Each is run. Failures go back to the model as feedback, for up to three rounds.
4. **Hide one.** With three or more wrong answers, one is hidden from the AI. A rule that only memorises the answers fails on the hidden one.
5. **Predict.** The rule's answer to a new question is sealed before the student's answer goes in.
6. **Admit doubt.** One wrong answer is never enough to name a rule. If nothing fits, it says so.

AI-written code is never passed to `exec` or `eval`. `whywrong/interpreter.py` runs a small subset of Python with no imports, files or network, no methods except `append` on a list, and with limits on steps, number size and list length.

## Results on simulated students

Run `python scripts/evaluate.py` to reproduce these. Each simulated student follows one library rule and answers at most 8 questions.

| Topic | Setting | Right rule | Wrong rule | Undecided | Average questions |
|---|---|---|---|---|---|
| Subtraction | WhyWrong picks the questions | 330/330 | 0 | 0 | 3.2 |
| Subtraction | Random questions | 214/330 | 0 | 116 | 5.1 |
| Subtraction | WhyWrong picks, 10% slips | 270/330 | 1 | 59 | 4.3 |
| Fractions | WhyWrong picks the questions | 300/300 | 0 | 0 | 2.4 |
| Fractions | Random questions | 294/300 | 0 | 6 | 2.7 |
| Fractions | WhyWrong picks, 10% slips | 279/300 | 1 | 20 | 3.2 |

The class quiz uses six fixed sums and no follow-up question:

| Topic | No slips | 10% slips |
|---|---|---|
| Subtraction | 330/330 right | 237/330 right, 0 wrong, 93 not named |
| Fractions | 300/300 right | 266/300 right, 0 wrong, 34 not named |

With slips, each answer has a 10% chance of being changed at random. Across 180 simulated students whose rule is **not** in the library, 1 was wrongly given a known rule.

These are simulated students who follow a rule exactly. This does not show how well it works with real children.

## Limits

- Two topics: whole-number subtraction and adding two fractions.
- Answers are typed or pasted. There is no photo upload.
- Students who change method halfway, or make many careless slips, will often get "not enough evidence".
- AI descriptions and teaching suggestions are not checked by running code. Only the rule is.

## Privacy

There are no accounts and no database. Answers are sent to the server to be tested and are not stored. If AI search is used, the sums and answers go to the AI provider, so don't enter names.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Put it online

`render.yaml` and `Dockerfile` are ready for Render: push to GitHub, choose New, then Blueprint, pick the repository and paste your `LLM_API_KEY` when asked. Any host that runs Docker also works.

## Related work

- Brown & Burton (1978) described student errors as consistent "buggy" procedures.
- [MalruleLib](https://arxiv.org/abs/2601.03217) turns documented misconceptions into executable procedures.

WhyWrong's focus is the classroom loop: propose a rule, test it, ask the deciding question, predict the next answer.

## Credits

Fonts: Kalam and Anek Latin (SIL Open Font License, in `static/fonts`). Code: MIT. Built with help from an AI coding assistant (Claude).
