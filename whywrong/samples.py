"""Made-up students for trying the app. Their answers are produced by running a rule."""
from . import unlisted
from .interpreter import Rule
from .topics import TOPICS


def _student(topic_id, name, hint, source, questions):
    topic = TOPICS[topic_id]
    rule = Rule(source, topic.n_args)
    return dict(name=name, hint=hint,
                answers=[dict(q=list(q), a=topic.predict(rule, q)) for q in questions])


def _lib(topic_id, rule_id):
    return next(r["source"] for r in TOPICS[topic_id].rules if r["id"] == rule_id)


SAMPLES = {
    "subtraction": [
        _student("subtraction", "Asha", "one wrong answer, two possible reasons",
                 _lib("subtraction", "smaller-from-larger"), [(52, 27)]),
        _student("subtraction", "Kabir", "mostly right, until a zero appears",
                 _lib("subtraction", "borrow-from-zero-stops"),
                 [(85, 32), (71, 38), (403, 158), (604, 237)]),
        _student("subtraction", "Meera", "a mistake the library doesn’t know",
                 unlisted.SUBTRACTION["reduces next column but still flips digits"],
                 [(71, 38), (83, 47), (92, 35), (68, 25), (54, 16)]),
    ],
    "fractions": [
        _student("fractions", "Dev", "one wrong answer, several possible reasons",
                 _lib("fractions", "lcd-no-scale"), [(1, 2, 1, 3)]),
        _student("fractions", "Isha", "wrong every time",
                 _lib("fractions", "add-tops-bottoms"), [(1, 2, 1, 3), (1, 4, 2, 5), (2, 3, 1, 6)]),
        _student("fractions", "Rohan", "a mistake the library doesn’t know",
                 unlisted.FRACTIONS["right top, larger bottom"],
                 [(1, 2, 1, 3), (1, 4, 2, 5), (2, 3, 1, 4), (1, 5, 1, 2)]),
    ],
}
