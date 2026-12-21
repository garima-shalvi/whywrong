"""Run every candidate rule against the student's answers and decide what we know.

The result is one of:
  all_correct  nothing is wrong yet
  no_fit       no rule we have reproduces these answers
  ambiguous    several rules fit; ask the question that separates them
  needs_more   one rule fits, but only one wrong answer supports it
  identified   one rule fits and at least two wrong answers support it
"""
from collections import defaultdict
from math import log2

from .interpreter import Rule, RuleError

MIN_WRONG = 2          # wrong answers needed before we name a rule
SLIP_MIN_ANSWERS = 5   # with this many answers, allow one careless slip


def candidates(topic, extra_rules=()):
    for r in topic.rules:
        yield r, topic.compiled[r["id"]], topic.signatures[r["id"]]
    correct = tuple(topic.key(topic.correct(q)) for q in topic.bank)
    for r in extra_rules:
        try:
            rule = Rule(r["source"], topic.n_args)
        except RuleError:
            continue
        sig = topic.signature(rule)
        if sig != correct:
            yield r, rule, sig


def diagnose(topic, answers, extra_rules=()):
    right = [topic.key(topic.correct(x["q"])) for x in answers]
    given = [topic.key(x["a"]) for x in answers]
    wrong = [i for i in range(len(answers)) if given[i] != right[i]]
    asked = {tuple(x["q"]) for x in answers}

    scored = []
    for info, rule, sig in candidates(topic, extra_rules):
        outs = [topic.predict(rule, x["q"]) for x in answers]
        miss = [i for i, o in enumerate(outs) if o is None or topic.key(o) != given[i]]
        explained = [i for i in wrong if i not in miss]
        scored.append(dict(info=info, rule=rule, sig=sig, outs=outs, miss=miss, explained=explained))

    marks = [dict(correct=topic.correct(x["q"]), ok=i not in wrong) for i, x in enumerate(answers)]
    base = dict(marks=marks, wrong=len(wrong), tested=len(scored), rules=[], question=None)

    if not wrong:
        possible = [s for s in scored if not s["miss"]]  # rules that would also be right so far
        q = ask(topic, possible or scored, asked, include_correct=True)
        return dict(base, status="all_correct", question=question(topic, q, []))

    fits = [s for s in scored if not s["miss"]]
    if not fits and len(answers) >= SLIP_MIN_ANSWERS:
        fits = [s for s in scored if len(s["miss"]) == 1 and len(s["explained"]) >= 3]
    fits = merge(fits)

    if not fits:
        near = sorted((s for s in scored if s["explained"]),
                      key=lambda s: (-len(s["explained"]), len(s["miss"])))[:3]
        return dict(base, status="no_fit", near=[view(topic, s) for s in near])

    rules = [view(topic, s) for s in fits]
    if len(fits) > 1:
        q = ask(topic, fits, asked)
        return dict(base, status="ambiguous", rules=rules, question=question(topic, q, fits))
    status = "identified" if len(fits[0]["explained"]) >= MIN_WRONG else "needs_more"
    q = revealing_question(topic, fits[0], scored, asked)
    return dict(base, status=status, rules=rules, question=question(topic, q, fits))


def merge(fits):
    """Rules that behave the same on every question in the bank are the same rule."""
    seen = {}
    for s in fits:
        seen.setdefault(s["sig"], s)
    return list(seen.values())


def view(topic, s):
    return dict(s["info"], outs=s["outs"], miss=s["miss"], explained=len(s["explained"]))


def question(topic, q, fits):
    if q is None:
        return None
    return dict(q=list(q), correct=topic.correct(q),
                predictions=[dict(id=s["info"]["id"], a=topic.predict(s["rule"], q)) for s in fits])


def ask(topic, rivals, asked, include_correct=False):
    """The question whose answer tells us most about which rival is true (highest entropy)."""
    best, best_score = None, 0
    for i, q in enumerate(topic.bank):
        if q in asked:
            continue
        groups = defaultdict(int)
        for s in rivals:
            groups[s["sig"][i]] += 1
        if include_correct:
            groups[topic.key(topic.correct(q))] += 1
        groups.pop(None, None)  # a rule that can't answer tells us little
        n = sum(groups.values())
        if not n:
            continue
        info = -sum(c / n * log2(c / n) for c in groups.values())
        # Small nudge towards simpler sums when the information is equal
        score = info - topic.size(q) / 1e5
        if info > 0 and (best is None or score > best_score):
            best, best_score = q, score
    return best


def revealing_question(topic, s, others, asked):
    """A fresh question where this rule gives a wrong answer that few other rules share."""
    best, best_score = None, None
    for i, q in enumerate(topic.bank):
        out = s["sig"][i]
        if q in asked or out is None or out == topic.key(topic.correct(q)):
            continue
        shared = sum(o["sig"][i] == out for o in others)
        score = (shared, topic.size(q), q)
        if best is None or score < best_score:
            best, best_score = q, score
    return best
