"""Can your AI model find rules that aren't in the library? Needs a key in .env.

Run: python scripts/check_ai.py
Makes up to 18 model calls (6 students, up to 3 rounds each).
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import app  # noqa: F401  (loads .env)
from whywrong import discover as ai
from whywrong import unlisted
from whywrong.interpreter import Rule
from whywrong.topics import TOPICS

if not ai.enabled():
    sys.exit("Set LLM_API_KEY and LLM_MODEL in .env first.")



last_unreadable = ""


def patient_call(messages):
    """Free plans limit use per minute, so wait up to 5 minutes per request."""
    global last_unreadable
    reply = ai.call_model(messages, patience=300,
                         on_wait=lambda s: print(f"       usage limit reached, waiting {s:.0f} seconds...", flush=True))
    if not ai._parse(reply):
        last_unreadable = reply
        print("       couldn't read the AI's reply, asking again...", flush=True)
    return reply


print("Testing 6 students. On a free plan this can take several minutes.\n", flush=True)
exact = finished = unfinished = 0
for topic, rules in ((TOPICS["subtraction"], unlisted.SUBTRACTION), (TOPICS["fractions"], unlisted.FRACTIONS)):
    for name, source in rules.items():
        rule, rng = Rule(source, topic.n_args), random.Random(name)
        # Five sums this student gets wrong, so one can be hidden from the AI
        wrong = [q for q in topic.bank if topic.key(topic.predict(rule, q)) != topic.key(topic.correct(q))]
        work = [dict(q=list(q), a=topic.predict(rule, q)) for q in rng.sample(wrong, 5)]
        try:
            out = ai.discover(topic, work, patient_call)
        except ai.AIError as e:
            unfinished += 1
            print(f"NOT RUN {name}\n       {e}", flush=True)
            continue
        finished += 1
        truth, same = topic.signature(rule), 0.0
        if out["found"]:
            got = topic.signature(Rule(out["found"][0]["source"], topic.n_args))
            same = sum(a == b for a, b in zip(truth, got)) / len(truth)
        exact += same == 1
        print(f"{'FOUND ' if same == 1 else 'PARTLY' if same else 'MISSED'} {name}\n"
              f"       AI's first accepted rule: {out['found'][0]['name'] if out['found'] else 'none'};"
              f" behaves the same on {same:.0%} of {len(truth)} questions", flush=True)
        for t in out["tried"] if not out["found"] else []:
            print(f"       tried: {t['name']} - {t['detail']}")
            if t["result"] == "unreadable":
                print(f"       last unreadable reply began: {last_unreadable[:300]!r}")
print(f"\nExactly right: {exact} of the {finished} that finished")
if unfinished:
    print(f"Not run: {unfinished}. These say nothing about the AI. Try again later.")
