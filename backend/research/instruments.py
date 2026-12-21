"""Versioned item validation shared by online, pilot and transcribed responses."""
import math
from typing import Literal

ItemKind = Literal["single", "multiple", "likert", "semantic", "text", "number", "slider", "ranking", "matrix"]


def missing(value):
    return value is None or value == "" or value == [] or value == {}


def applicable(question, questions, answers):
    condition = question.get("show_if")
    if not condition:
        return True
    for position, earlier in enumerate(questions):
        if earlier.get("variable") == condition["variable"]:
            return position < len(answers) and answers[position] == condition["option"]
    return False


def check_answers(questions, answers, *, transcription=False, timed_out=()):
    if len(questions) != len(answers):
        return "Provide one response value per question."
    flags = set(timed_out)
    if len(flags) != len(timed_out) or any(
        i < 0 or i >= len(questions) or not questions[i].get("time_limit_seconds")
        or answers[i] is not None or not applicable(questions[i], questions, answers) for i in flags
    ):
        return "Timeouts may mark only displayed, unanswered questions with a time limit."
    for index, (q, value) in enumerate(zip(questions, answers), 1):
        kind = q.get("kind", "single")
        size = len(q["options"])

        def choice(option):
            return type(option) is int and 0 <= option < size

        if not applicable(q, questions, answers):
            if not missing(value):
                return f"Question {index}: omit the answer because the display condition was not met."
            continue
        if missing(value):
            valid = transcription or index - 1 in flags or not q.get("required", True)
        elif kind in {"single", "likert", "semantic"}:
            valid = choice(value)
        elif kind in {"multiple", "ranking"}:
            valid = (isinstance(value, list) and all(choice(option) for option in value)
                     and len(set(value)) == len(value) and (kind != "ranking" or len(value) == size))
        elif kind == "text":
            valid = isinstance(value, str) and bool(value.strip()) and len(value) <= 4000
        elif kind in {"number", "slider"}:
            valid = type(value) in {int, float} and abs(value) <= 1e15 and math.isfinite(value)
            if valid and kind == "slider":
                valid = type(value) is int
            if valid and q.get("minimum") is not None:
                valid = value >= q["minimum"]
            if valid and q.get("maximum") is not None:
                valid = value <= q["maximum"]
        elif kind == "matrix":
            valid = (isinstance(value, dict) and value.keys() == {str(i) for i in range(len(q["rows"]))}
                     and all(choice(option) for option in value.values()))
        else:
            valid = False
        if not valid:
            return f"Question {index}: provide a valid response."
    return None
