"""Sort a whole class by the reason behind their mistakes, not by their marks."""
import random
from itertools import combinations

from . import unlisted
from .diagnose import MIN_WRONG, diagnose
from .interpreter import Rule
from .topics import TOPICS

QUIZ_LENGTH = 6


def pick_quiz(topic, length=QUIZ_LENGTH):
    """Choose sums that, together, catch every known rule and tell them apart.

    Greedy: each step adds the sum that newly separates the most pairs of rules
    and gives the most rules another wrong answer, up to the number we need.
    """
    sigs = list(topic.signatures.values())
    right = [topic.key(topic.correct(q)) for q in topic.bank]
    pairs = list(combinations(range(len(sigs)), 2))
    chosen, separated, caught = [], set(), [0] * len(sigs)
    for _ in range(length):
        def gain(i):
            if i in chosen:
                return (-1, 0)
            new_pairs = sum(p not in separated and sigs[p[0]][i] != sigs[p[1]][i] for p in pairs)
            new_wrong = sum(caught[k] < MIN_WRONG and s[i] != right[i] for k, s in enumerate(sigs))
            return (new_pairs + 3 * new_wrong, -topic.size(topic.bank[i]))
        best = max(range(len(topic.bank)), key=gain)
        chosen.append(best)
        separated |= {p for p in pairs if sigs[p[0]][best] != sigs[p[1]][best]}
        caught = [c + (s[best] != right[best]) for c, s in zip(caught, sigs)]
    return sorted((list(topic.bank[i]) for i in chosen), key=lambda q: (topic.size(q), q))


def group_class(topic, students):
    rules, follow_up, unknown, correct = {}, [], [], []
    for s in students:
        d = diagnose(topic, s["answers"])
        entry = dict(name=s["name"], wrong=d["wrong"])
        if d["status"] == "identified":
            r = d["rules"][0]
            g = rules.setdefault(r["id"], dict(kind="rule", name=r["name"], why=r["why"], teach=r["teach"], students=[]))
            g["students"].append(entry)
        elif d["status"] == "all_correct":
            correct.append(entry)
        elif d["status"] == "no_fit":
            unknown.append(entry)
        else:
            q = d["question"]
            follow_up.append(dict(entry, question=q["q"] if q else None))
    groups = sorted(rules.values(), key=lambda g: -len(g["students"]))
    for kind, members in (("follow_up", follow_up), ("unknown", unknown), ("correct", correct)):
        if members:
            groups.append(dict(kind=kind, students=members))
    return dict(total=len(students), groups=groups)


def _sample_class(topic, quiz):
    """40 made-up students. Their answers come from running rules, with a few slips."""
    rng = random.Random(40)
    if topic.id == "subtraction":
        mix = {"smaller-from-larger": 11, "borrow-no-reduce": 7, "zero-minus-n-is-n": 4, "borrow-from-zero-stops": 3}
        odd = unlisted.SUBTRACTION["reduces next column but still flips digits"]
    else:
        mix = {"add-tops-bottoms": 12, "lcd-no-scale": 7, "scales-first-only": 4, "larger-bottom": 3}
        odd = unlisted.FRACTIONS["right top, larger bottom"]
    students = []
    for rule_id, n in mix.items():
        students += [[topic.predict(topic.compiled[rule_id], q) for q in quiz] for _ in range(n)]
    students += [[topic.predict(Rule(odd, topic.n_args), q) for q in quiz] for _ in range(2)]
    while len(students) < 40:
        answers = [topic.correct(q) for q in quiz]
        if len(students) >= 37:  # knows the method, made one careless slip
            i = rng.randrange(len(quiz))
            answers[i] = answers[i] + 1 if topic.id == "subtraction" else [answers[i][0] + 1, answers[i][1]]
        students.append(answers)
    rng.shuffle(students)
    return dict(sums=quiz, rows=[dict(name=f"S{i:02d}", cells=a) for i, a in enumerate(students, 1)])


QUIZZES = {t.id: pick_quiz(t) for t in TOPICS.values()}
SAMPLE_CLASSES = {t.id: _sample_class(t, QUIZZES[t.id]) for t in TOPICS.values()}
