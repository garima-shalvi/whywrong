import json
import random

import pytest
from fastapi.testclient import TestClient

import app as web
from whywrong import discover as ai
from whywrong import unlisted
from whywrong.classroom import QUIZZES
from whywrong.diagnose import diagnose
from whywrong.interpreter import Rule, RuleError
from whywrong.topics import TOPICS

SUB, FRA = TOPICS["subtraction"], TOPICS["fractions"]
client = TestClient(web.app)


def student(topic, source, questions):
    rule = Rule(source, topic.n_args)
    return [dict(q=list(q), a=topic.predict(rule, q)) for q in questions]


# --- the interpreter refuses anything dangerous -------------------------------
@pytest.mark.parametrize("body", [
    "return __import__('os').system('ls')", "return open('x')", "return a.__class__",
    "import os\n    return 1", "return eval('1')", "return [x for x in range(3)]",
    "return (lambda: 1)()", "return f'{a}'", "return 35", "return a ** b", "return a << 9",
    "return None", "global a\n    return a", "return a[0:1]",
])
def test_refuses(body):
    with pytest.raises(RuleError):
        Rule(f"def rule(a, b):\n    {body}", 2).run([52, 27])


@pytest.mark.parametrize("body", [
    "while True:\n        pass", "for i in range(1000000000000):\n        pass",
    "while True:\n        a = a * a", "x = [1]\n    while True:\n        x = x + x",
    "x = [1]\n    while True:\n        x = [x, x]", "return rule(a, b)", "return a // 0",
    "return digits(a)[9]", "break", "return zzz", "return range(1, 10, 0)", "a = 1",
])
def test_stops_runaway_or_broken_rules(body):
    with pytest.raises(RuleError):
        Rule(f"def rule(a, b):\n    {body}", 2).run([52, 27])


@pytest.mark.parametrize("source", ["", "x = 1", "def other(a, b):\n    return 1", "def rule(a):\n    return 1",
                                    "@x\ndef rule(a, b):\n    return 1", "def rule(a, b=1):\n    return 1", "((((("])
def test_refuses_wrong_shape(source):
    with pytest.raises(RuleError):
        Rule(source, 2)


# --- library rules do what their descriptions say (worked by hand) ------------
@pytest.mark.parametrize("rule_id,q,a", [
    ("smaller-from-larger", (52, 27), 35), ("smaller-from-larger", (71, 38), 47),
    ("borrow-no-reduce", (52, 27), 35), ("borrow-no-reduce", (71, 38), 43),
    ("zero-when-stuck", (52, 27), 30), ("borrow-adds", (52, 27), 45),
    ("always-borrow", (58, 23), 25), ("zero-minus-n-is-n", (50, 26), 36),
    ("zero-minus-n-is-0", (50, 26), 30), ("borrow-from-zero-stops", (403, 158), 345),
    ("borrow-skips-zero", (403, 158), 155), ("stops-early", (452, 27), 25), ("adds-instead", (52, 27), 79),
])
def test_subtraction_rules(rule_id, q, a):
    assert SUB.predict(SUB.compiled[rule_id], q) == a


@pytest.mark.parametrize("rule_id,a", [
    ("add-tops-bottoms", [2, 10]), ("add-tops-multiply-bottoms", [2, 24]), ("lcd-no-scale", [2, 12]),
    ("larger-bottom", [2, 6]), ("first-bottom", [2, 4]), ("multiplies", [1, 24]), ("scales-first-only", [7, 24]),
    ("scales-own-bottom", [10, 24]), ("cross-then-add-bottoms", [10, 10]), ("scales-by-adding", [16, 12]),
])
def test_fraction_rules(rule_id, a):
    assert FRA.predict(FRA.compiled[rule_id], (1, 4, 1, 6)) == a


@pytest.mark.parametrize("topic", TOPICS.values(), ids=lambda t: t.id)
def test_library_rules_are_wrong_and_distinct(topic):
    correct = tuple(topic.key(topic.correct(q)) for q in topic.bank)
    sigs = list(topic.signatures.values())
    assert len(set(sigs)) == len(sigs) and correct not in sigs


# --- diagnosis ----------------------------------------------------------------
def test_two_reasons_then_separated():
    d = diagnose(SUB, [dict(q=[52, 27], a=35)])
    assert d["status"] == "ambiguous"
    assert {r["id"] for r in d["rules"]} == {"smaller-from-larger", "borrow-no-reduce"}
    p = {x["id"]: x["a"] for x in d["question"]["predictions"]}
    assert p["smaller-from-larger"] != p["borrow-no-reduce"]
    d = diagnose(SUB, [dict(q=[52, 27], a=35), dict(q=[71, 38], a=47)])
    assert d["status"] == "identified" and d["rules"][0]["id"] == "smaller-from-larger"


def test_all_correct_and_unknown():
    assert diagnose(SUB, [dict(q=[52, 27], a=25)])["status"] == "all_correct"
    assert diagnose(SUB, [dict(q=[52, 27], a=11), dict(q=[71, 38], a=99)])["status"] == "no_fit"


def test_one_slip_is_allowed():
    work = student(SUB, next(r["source"] for r in SUB.rules if r["id"] == "smaller-from-larger"),
                   [(52, 27), (71, 38), (83, 47), (64, 29), (92, 35)])
    work[2]["a"] += 1
    d = diagnose(SUB, work)
    assert d["status"] == "identified" and d["rules"][0]["miss"] == [2]


def test_equal_fractions_count_as_same_answer():
    d = diagnose(FRA, [dict(q=[1, 4, 1, 4], a=[1, 4]), dict(q=[1, 2, 1, 3], a=[2, 5])])
    assert d["rules"][0]["id"] == "add-tops-bottoms"


@pytest.mark.parametrize("topic", TOPICS.values(), ids=lambda t: t.id)
def test_questions_lead_to_the_true_rule(topic):
    """Answering only WhyWrong's own questions, every library student is found."""
    for r in topic.rules:
        rule, work = topic.compiled[r["id"]], []
        q = random.Random(r["id"]).choice(topic.bank)
        for _ in range(10):
            work.append(dict(q=list(q), a=topic.predict(rule, q)))
            d = diagnose(topic, work)
            if d["status"] == "identified":
                break
            q = d["question"]["q"]
        assert d["status"] == "identified" and d["rules"][0]["id"] == r["id"], r["id"]


# --- AI discovery, with a stand-in model ---------------------------------------
NEW = unlisted.SUBTRACTION["reduces next column but still flips digits"]
MEERA = student(SUB, NEW, [(71, 38), (83, 47), (92, 35), (68, 25), (54, 16)])


def reply(*sources):
    return "```json\n" + json.dumps({"rules": [dict(name=f"r{i}", why="w", teach="t", source=s)
                                               for i, s in enumerate(sources)]}) + "\n```"


def test_ai_rule_is_found_after_feedback_and_hidden_answer_stays_hidden():
    seen, replies = [], iter([reply("def rule(a, b):\n    return a + 1"), reply(NEW)])

    def fake(messages):
        seen.append(json.dumps(messages, ensure_ascii=False))
        return next(replies)

    out = ai.discover(SUB, MEERA, fake)
    assert [t["result"] for t in out["tried"]] == ["fails", "fits"]
    assert out["hidden"] == 4 and all("54 − 16" not in s for s in seen)
    d = diagnose(SUB, MEERA, out["found"])
    assert d["status"] == "identified" and d["rules"][0]["origin"] == "ai"


def test_memorised_rule_fails_the_hidden_answer():
    cheat = ("def rule(a, b):\n    if a == 7 * 10 + 1:\n        return 3 * 10 + 7\n    if a == 8 * 10 + 3:\n"
             "        return 3 * 10 + 4\n    if a == 9 * 10 + 2:\n        return 5 * 10 + 3\n    return 4 * 10 + 3")
    out = ai.discover(SUB, MEERA, lambda m: reply(cheat))
    assert not out["found"] and "hidden" in out["tried"][0]["detail"]


@pytest.mark.parametrize("text", ["", "sorry", "{", '{"rules": 5}', '{"rules": ["x"]}', "[]"])
def test_bad_ai_replies_are_handled(text):
    assert ai.discover(SUB, MEERA, lambda m: text)["found"] == []


# --- web API --------------------------------------------------------------------
def test_api(monkeypatch):
    assert client.get("/").status_code == 200
    ok = client.post("/api/diagnose", json=dict(topic="fractions", answers=[dict(q=[1, 2, 1, 3], a=[2, 5])]))
    assert ok.status_code == 200 and ok.json()["rules"]
    for bad in (dict(topic="x", answers=[dict(q=[5, 2], a=3)]), dict(topic="subtraction", answers=[]),
                dict(topic="subtraction", answers=[dict(q=[2, 5], a=3)]),
                dict(topic="subtraction", answers=[dict(q=[5, 2], a=[3, 1])]),
                dict(topic="fractions", answers=[dict(q=[1, 0, 1, 2], a=[1, 1])]),
                dict(topic="fractions", answers=[dict(q=[1, 2, 1, 2], a=[1, 0])])):
        assert client.post("/api/diagnose", json=bad).status_code in (400, 422), bad
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert client.post("/api/discover", json=dict(topic="subtraction", answers=MEERA)).status_code == 503


def test_ai_requests_are_limited(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_MODEL", "m")
    monkeypatch.setattr(web.ai, "discover", lambda t, a: dict(found=[], tried=[], hidden=None))
    codes = [client.post("/api/discover", json=dict(topic="subtraction", answers=MEERA)).status_code for _ in range(6)]
    assert codes == [200] * 5 + [429]


# --- whole class ------------------------------------------------------------------
@pytest.mark.parametrize("topic", TOPICS.values(), ids=lambda t: t.id)
def test_one_quiz_names_every_known_rule(topic):
    for r in topic.rules:
        d = diagnose(topic, student(topic, r["source"], QUIZZES[topic.id]))
        assert d["status"] == "identified" and d["rules"][0]["id"] == r["id"], r["id"]


@pytest.mark.parametrize("topic", ["subtraction", "fractions"])
def test_sample_class(topic):
    c = client.get("/api/config").json()["classes"][topic]
    body = dict(topic=topic, students=[dict(name=r["name"], answers=[dict(q=q, a=a) for q, a in zip(c["sums"], r["cells"])])
                                       for r in c["rows"]])
    out = client.post("/api/class", json=body).json()
    assert out["total"] == 40 == sum(len(g["students"]) for g in out["groups"])
    sizes = [len(g["students"]) for g in out["groups"] if g["kind"] == "rule"]
    assert sizes == sorted(sizes, reverse=True) and sum(sizes) == (25 if topic == "subtraction" else 26)


def test_class_rejects_bad_input():
    one = dict(name="S1", answers=[dict(q=[2, 5], a=3)])
    assert client.post("/api/class", json=dict(topic="subtraction", students=[one])).status_code == 400
    assert client.post("/api/class", json=dict(topic="subtraction", students=[])).status_code == 422
    assert client.post("/api/class", json=dict(topic="subtraction", students=[one] * 61)).status_code == 422


# --- usage limits ------------------------------------------------------------------
def fake_service(monkeypatch, *responses):
    queue, slept = iter(responses), []
    monkeypatch.setattr(ai.httpx, "post", lambda url, **k: ai.httpx.Response(
        request=ai.httpx.Request("POST", url), **next(queue)))
    monkeypatch.setattr(ai.time, "sleep", slept.append)
    return slept


GOOD = dict(status_code=200, json={"choices": [{"message": {"content": "hi"}}]})


def test_waits_and_retries_when_limited(monkeypatch):
    slept = fake_service(monkeypatch, dict(status_code=429, headers={"retry-after": "7"}), dict(status_code=429), GOOD)
    assert ai.call_model([]) == "hi" and slept == [8, 20]


def test_gives_up_when_the_wait_is_too_long(monkeypatch):
    slept = fake_service(monkeypatch, dict(status_code=429, headers={"retry-after": "3000"}))
    with pytest.raises(ai.AIError, match="usage limit"):
        ai.call_model([])
    assert slept == []


def test_bad_key_is_not_retried(monkeypatch):
    slept = fake_service(monkeypatch, dict(status_code=401))
    with pytest.raises(ai.AIError, match="401"):
        ai.call_model([])
    assert slept == []


# --- untidy AI replies ---------------------------------------------------------------
ONE = json.dumps(dict(name="n", why="w", teach="t", source=NEW.strip()))
LINES = json.dumps({"rules": [dict(name="n", source=NEW.strip().split("\n"))]})


@pytest.mark.parametrize("text", [
    '{"rules":[' + ONE + "]}", "[" + ONE + "]", ONE, LINES,
    "<think>maybe {this}</think> Here you go:\n```json\n{\"rules\":[" + ONE + "]}\n```\nHope it helps {ok}!",
    '{"rules":[' + ONE + ',{"name":"cut off","source":"def ru',          # reply cut short
    '{"rules":[' + ONE + ",]}",                                          # trailing comma
    '{"rules":[' + ONE.replace('"why": "w"', r'"why": "a \- b"') + "]}",  # bad escape
    '{"rules":[{"name":"n","source":"""' + NEW.strip() + '"""}]}',       # Python string
    '{"rules":[' + ONE.replace("\\n", "\\\\n") + "]}",                   # escaped twice
    '{"rules":[' + ONE.replace("\\n", "\n") + "]}",                      # raw line breaks
    "The rule is:\n```python\n" + NEW.strip() + "\n```",                 # plain code
    '{"rules":["oops",' + ONE + "]}",
])
def test_untidy_replies_are_read(text):
    assert ai.discover(SUB, MEERA, lambda m: text)["found"], text


def test_unreadable_reply_is_retried_and_reported():
    replies = iter(["", "sorry", reply(NEW)])
    out = ai.discover(SUB, MEERA, lambda m: next(replies))
    assert out["found"] and [t["result"] for t in out["tried"]] == ["unreadable", "unreadable", "fits"]
    calls = []
    out = ai.discover(SUB, MEERA, lambda m: calls.append(1) or "sorry")
    assert not out["found"] and len(calls) == 3


# --- ordinary Python list code is accepted, safely ------------------------------------
@pytest.mark.parametrize("body", [
    # append, zip, reversed, [0] * n, enumerate and divmod, all for the same S10-style rule
    """    top = digits(a)
    bot = digits(b, len(top))
    out = []
    owe = 0
    for t, u in zip(top, bot):
        t -= owe
        owe = 0
        if t < u:
            owe = 1
        out.append(abs(t - u))
    return number(out)""",
    """    top = digits(a)
    bot = digits(b, len(top))
    out = [0] * len(top)
    owe = 0
    for i, t in enumerate(top):
        d = t - owe - bot[i]
        owe = int(d < 0)
        out[i] = abs(d)
    total = 0
    for d in reversed(out):
        total = total * 10 + d
    return total""",
])
def test_ordinary_list_code_works(body):
    rule = Rule("def rule(a, b):\n" + body, 2)
    assert all(SUB.predict(rule, q) == SUB.predict(Rule(NEW, 2), q) for q in SUB.bank)


@pytest.mark.parametrize("body", [
    "x = [1]\n    x.append(x)\n    return 1", "x = [1]\n    x.append([1])\n    return 1",
    "x = [1]\n    while True:\n        x.append(1)", "x = [1] * 1000000000000\n    return 1",
    "x = [1]\n    f = x.append\n    return 1", "x = [1]\n    return x.append.__self__",
    "x = [1]\n    x.extend([1])\n    return 1", "a.append(1)\n    return a", "return number.append(1)",
    "x = zip([1], [2])\n    while True:\n        x = zip(x, x)", "return reversed(reversed)", "return str(a)",
    "x = zip([1], [2])\n    y = zip(x, x)\n    return 1", "return zip(a, b)", "return int([1])",
])
def test_list_code_stays_safe(body):
    with pytest.raises(RuleError):
        Rule(f"def rule(a, b):\n    {body}", 2).run([52, 27])


def test_rules_that_cannot_run_get_another_try():
    replies = iter([reply("def rule(a, b):\n    return str(a)")] * 2 + [reply("def rule(a, b):\n    return a")] * 2 + [reply(NEW)])
    assert ai.discover(SUB, MEERA, lambda m: next(replies))["found"]
