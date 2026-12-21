"""WhyWrong web app. Run with:  uvicorn app:app --reload"""
import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictInt

from whywrong import discover as ai
from whywrong.classroom import QUIZZES, SAMPLE_CLASSES, group_class
from whywrong.diagnose import diagnose
from whywrong.samples import SAMPLES
from whywrong.topics import TOPICS

HERE = Path(__file__).parent


def load_env():
    """Read .env for local use. Real environment variables win."""
    path = HERE / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


load_env()
app = FastAPI(title="WhyWrong")


class Answer(BaseModel):
    q: list[StrictInt] = Field(max_length=4)
    a: StrictInt | list[StrictInt]


class FoundRule(BaseModel):
    id: str = Field(max_length=20)
    name: str = Field(max_length=80)
    why: str = Field(default="", max_length=500)
    teach: str = Field(default="", max_length=500)
    source: str = Field(max_length=2500)
    hidden: int | None = None


class Work(BaseModel):
    topic: str
    answers: list[Answer] = Field(min_length=1, max_length=30)
    ai_rules: list[FoundRule] = Field(default=[], max_length=4)


class Student(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    answers: list[Answer] = Field(min_length=1, max_length=15)


class ClassWork(BaseModel):
    topic: str
    students: list[Student] = Field(min_length=1, max_length=60)


def read(work):
    topic = TOPICS.get(work.topic)
    if not topic:
        raise HTTPException(400, "Unknown topic.")
    return topic, read_answers(topic, work.answers)


def read_answers(topic, items):
    answers = [x.model_dump() for x in items]
    try:
        for x in answers:
            topic.check_question(x["q"])
            topic.check_answer(x["a"])
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return answers


# A public demo spends your API credit, so AI requests are limited.
_lock = threading.Lock()
_recent = defaultdict(deque)
_today = {"day": None, "n": 0}


def spend(ip):
    now, day = time.time(), time.strftime("%Y-%m-%d")
    with _lock:
        if _today["day"] != day:
            _today.update(day=day, n=0)
            _recent.clear()
        calls = _recent[ip]
        while calls and now - calls[0] > 60:
            calls.popleft()
        if len(calls) >= 5:
            raise HTTPException(429, "Too many AI searches in a minute. Wait a little and try again.")
        if _today["n"] >= int(os.getenv("AI_DAILY_LIMIT", "200")):
            raise HTTPException(429, "Today’s AI limit for this demo is used up. Known rules still work.")
        calls.append(now)
        _today["n"] += 1


@app.get("/api/config")
def config():
    return dict(ai=ai.enabled(), samples=SAMPLES, quizzes=QUIZZES, classes=SAMPLE_CLASSES,
                topics={t.id: dict(title=t.title, rules=len(t.rules)) for t in TOPICS.values()})


@app.post("/api/diagnose")
def api_diagnose(work: Work):
    topic, answers = read(work)
    return diagnose(topic, answers, [dict(r.model_dump(), origin="ai") for r in work.ai_rules])


@app.post("/api/class")
def api_class(work: ClassWork):
    topic = TOPICS.get(work.topic)
    if not topic:
        raise HTTPException(400, "Unknown topic.")
    return group_class(topic, [dict(name=s.name, answers=read_answers(topic, s.answers)) for s in work.students])


@app.post("/api/discover")
def api_discover(work: Work, request: Request):
    topic, answers = read(work)
    if not ai.enabled():
        raise HTTPException(503, "AI search is switched off. Set LLM_API_KEY and LLM_MODEL to turn it on.")
    spend(request.client.host if request.client else "?")
    try:
        return ai.discover(topic, answers)
    except ai.AIError as e:
        raise HTTPException(502, str(e)) from None


@app.get("/")
def home():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
