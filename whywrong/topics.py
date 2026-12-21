"""What a question looks like in each topic, and the questions we may ask."""
import random
from math import gcd

from .interpreter import Rule, RuleError
from .library import FRACTIONS, SUBTRACTION

INVALID = None  # what we record when a rule crashes or returns nonsense


class Topic:
    def __init__(self, id, title, n_args, rules, bank):
        self.id, self.title, self.n_args, self.rules, self.bank = id, title, n_args, rules, bank
        self.compiled = {}
        self.signatures = {}
        for r in rules:
            self.compiled[r["id"]] = Rule(r["source"], n_args)
        for r in rules:
            self.signatures[r["id"]] = self.signature(self.compiled[r["id"]])

    def predict(self, rule, q):
        try:
            return self.clean(rule.run(list(q)))
        except RuleError:
            return INVALID

    def signature(self, rule):
        """How the rule behaves on every question in the bank. Same signature = same rule to us."""
        return tuple(self.key(self.predict(rule, q)) for q in self.bank)


class Subtraction(Topic):
    def correct(self, q):
        return q[0] - q[1]

    def clean(self, v):
        return v if type(v) is int and v >= 0 else INVALID

    def key(self, v):
        return v

    def check_question(self, q):
        if len(q) != 2 or not 0 <= q[1] <= q[0] <= 9999:
            raise ValueError("Use whole numbers up to 9999, with the larger number first.")

    def check_answer(self, a):
        if type(a) is not int or not 0 <= a <= 99999:
            raise ValueError("The answer must be a whole number.")

    def text(self, q):
        return f"{q[0]} − {q[1]}"

    def answer_text(self, a):
        return "no answer" if a is None else str(a)

    def size(self, q):
        return q[0]


class Fractions(Topic):
    def correct(self, q):
        n, d = q[0] * q[3] + q[2] * q[1], q[1] * q[3]
        g = gcd(n, d)
        return [n // g, d // g]

    def clean(self, v):
        ok = isinstance(v, list) and len(v) == 2 and all(type(x) is int for x in v) and v[0] >= 0 and v[1] > 0
        return v if ok else INVALID

    def key(self, v):
        """2/6 and 1/3 count as the same answer, because students may simplify."""
        if v is None:
            return None
        g = gcd(*v)
        return (v[0] // g, v[1] // g)

    def check_question(self, q):
        if len(q) != 4 or not all(1 <= x <= 99 for x in q):
            raise ValueError("Use whole numbers from 1 to 99 in each fraction.")

    def check_answer(self, a):
        if not (isinstance(a, list) and len(a) == 2 and all(type(x) is int for x in a)
                and 0 <= a[0] <= 99999 and 1 <= a[1] <= 99999):
            raise ValueError("The answer must be a fraction, such as 2/5.")

    def text(self, q):
        return f"{q[0]}/{q[1]} + {q[2]}/{q[3]}"

    def answer_text(self, a):
        return "no answer" if a is None else f"{a[0]}/{a[1]}"

    def size(self, q):
        return q[1] * q[3]


def _subtraction_bank():
    rng = random.Random(7)
    bank = set()
    while len(bank) < 120:
        a, b = rng.randint(21, 98), rng.randint(11, 89)
        if a - b >= 3:
            bank.add((a, b))
    while len(bank) < 170:  # three digits, often with a zero on top
        a = rng.choice([rng.randint(2, 9) * 100 + rng.randint(1, 9), rng.randint(201, 989)])
        b = rng.randint(101, 899)
        if a - b >= 20:
            bank.add((a, b))
    while len(bank) < 190:  # different lengths
        bank.add((rng.randint(201, 989), rng.randint(12, 98)))
    return sorted(bank)


def _fraction_bank():
    out = []
    for d1 in range(2, 8):
        for d2 in range(2, 8):
            for n1 in range(1, min(d1, 4)):
                for n2 in range(1, min(d2, 4)):
                    if gcd(n1, d1) == 1 and gcd(n2, d2) == 1:
                        out.append((n1, d1, n2, d2))
    return sorted(random.Random(7).sample(out, 130))


TOPICS = {
    "subtraction": Subtraction("subtraction", "Subtraction", 2, SUBTRACTION, _subtraction_bank()),
    "fractions": Fractions("fractions", "Adding fractions", 4, FRACTIONS, _fraction_bank()),
}
