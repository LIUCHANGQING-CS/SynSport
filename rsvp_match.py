"""Explainable activity recommendations based on the member's own profile."""
from datetime import datetime
from zoneinfo import ZoneInfo

CAMPUS = ZoneInfo("Asia/Kuala_Lumpur")
SKILL_ORDER = {"beginner": 0, "intermediate": 1, "advanced": 2}


def match_activity(connection, account_id, activity):
    reasons = []
    score = 0
    preference = connection.execute(
        "SELECT skill FROM sports WHERE account_id=? AND sport=?", (account_id, activity["sport"])
    ).fetchone()
    if preference:
        score += 50
        reasons.append("Your preferred sport")
        if activity["skill"] == "all" or SKILL_ORDER.get(preference["skill"]) == SKILL_ORDER.get(activity["skill"]):
            score += 25
            reasons.append("Your skill level fits")
    starts = datetime.fromisoformat(activity["starts_at"]).astimezone(CAMPUS)
    ends = datetime.fromisoformat(activity["ends_at"]).astimezone(CAMPUS)
    if starts.date() == ends.date():
        slot = connection.execute(
            "SELECT 1 FROM availability WHERE account_id=? AND weekday=? AND start<=? AND end>=? LIMIT 1",
            (account_id, starts.weekday(), starts.strftime("%H:%M"), ends.strftime("%H:%M")),
        ).fetchone()
        if slot:
            score += 25
            reasons.append("Fits your availability")
    return {"score": score, "reasons": reasons}
