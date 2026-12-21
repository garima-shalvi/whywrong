"""Measure WhyWrong on simulated students. Run: python scripts/evaluate.py

Each student follows one rule, starts with 2 random questions, then answers the
follow-up questions. These are simulated students, not real children.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from whywrong import unlisted
from whywrong.classroom import QUIZZES
from whywrong.diagnose import diagnose
from whywrong.interpreter import Rule
from whywrong.topics import TOPICS

PER_RULE, MAX_QUESTIONS = 30, 8


def simulate(topic, rule, rng, smart, slip=0.0):
    def answer(q):
        a = topic.predict(rule, q)
        if rng.random() < slip:
            a = a + rng.choice([1, 10]) if topic.id == "subtraction" else [a[0] + 1, a[1]]
        work.append(dict(q=list(q), a=a))

    work, pool = [], rng.sample(topic.bank, 40)
    answer(pool.pop())
    answer(pool.pop())
    while True:
        d = diagnose(topic, work)
        if d["status"] == "identified" or len(work) >= MAX_QUESTIONS:
            return d, len(work)
        q = tuple(d["question"]["q"]) if smart and d["question"] else None
        while q is None:
            c = pool.pop()
            q = c if list(c) not in [w["q"] for w in work] else None
        answer(q)


def known(topic, smart, slip=0.0):
    rng, right, wrong, used, n = random.Random(1), 0, 0, 0, 0
    for r in topic.rules:
        for _ in range(PER_RULE):
            d, k = simulate(topic, topic.compiled[r["id"]], rng, smart, slip)
            n, used = n + 1, used + k
            if d["status"] == "identified":
                ok = d["rules"][0]["id"] == r["id"]
                right, wrong = right + ok, wrong + (not ok)
    print(f"  {'WhyWrong questions' if smart else 'random questions  '}  slips {slip:>3.0%}:  "
          f"right {right}/{n} ({right / n:.1%}), wrong rule {wrong}, undecided {n - right - wrong}, "
          f"average {used / n:.1f} questions")


for topic in TOPICS.values():
    print(f"\n{topic.title}: {len(topic.rules)} known rules x {PER_RULE} simulated students, at most {MAX_QUESTIONS} questions")
    known(topic, True)
    known(topic, False)
    known(topic, True, 0.1)
    rng, named, n = random.Random(1), 0, 0
    for src in (unlisted.SUBTRACTION if topic.id == "subtraction" else unlisted.FRACTIONS).values():
        for _ in range(PER_RULE):
            d, _k = simulate(topic, Rule(src, topic.n_args), rng, True)
            n, named = n + 1, named + (d["status"] == "identified")
    print(f"  students with a rule we don't know: wrongly given a known rule {named}/{n} ({named / n:.1%})")

    for slip in (0.0, 0.1):  # the class quiz: six fixed sums, no follow-up question
        rng, right, wrong, n = random.Random(2), 0, 0, 0
        for r in topic.rules:
            for _ in range(PER_RULE):
                work = []
                for q in QUIZZES[topic.id]:
                    a = topic.predict(topic.compiled[r["id"]], q)
                    if rng.random() < slip:
                        a = a + rng.choice([1, 10]) if topic.id == "subtraction" else [a[0] + 1, a[1]]
                    work.append(dict(q=q, a=a))
                d = diagnose(topic, work)
                n += 1
                if d["status"] == "identified":
                    ok = d["rules"][0]["id"] == r["id"]
                    right, wrong = right + ok, wrong + (not ok)
        print(f"  class quiz, slips {slip:>3.0%}: right {right}/{n}, wrong rule {wrong}, not named {n - right - wrong}")
