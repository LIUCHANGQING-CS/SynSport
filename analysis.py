"""Compute categorical distributions and render standalone SVG charts."""
import base64
import json
import re
import statistics
from html import escape
from textwrap import wrap

from backend.research.instruments import applicable


def distribution(questions, records):
    observed = [[] for _ in questions]
    inapplicable = [0] * len(questions)
    timeouts = [0] * len(questions)
    total = 0
    for record in records:
        total += 1
        answers = json.loads(record["answers"])
        timed_out = set(json.loads(record["timed_out"] or "[]")) if "timed_out" in record.keys() else set()
        for index, values in enumerate(observed):
            if not applicable(questions[index], questions, answers):
                inapplicable[index] += 1
                continue
            if index < len(answers) and answers[index] not in (None, "", [], {}):
                values.append(answers[index])
            elif index in timed_out:
                timeouts[index] += 1
    counts, items = [], []
    for q, values, skipped, timed_out in zip(questions, observed, inapplicable, timeouts):
        kind = q.get("kind", "single")
        valid = []
        bucket = [0] * len(q["options"])
        for value in values:
            if kind in {"number", "slider"} and type(value) in {int, float}:
                valid.append(value)
            elif kind == "text" and isinstance(value, str):
                valid.append(value)
            elif kind == "matrix" and isinstance(value, dict):
                valid.append(value)
            else:
                selected = value[:1] if kind == "ranking" and isinstance(value, list) else value
                selected = selected if isinstance(selected, list) else [selected]
                if selected and all(type(code) is int and 0 <= code < len(bucket) for code in selected):
                    valid.append(value)
                    for code in set(selected):
                        bucket[code] += 1
        n = len(valid)
        result = {"answered": n, "missing": total - n - skipped, "not_applicable": skipped, "kind": kind,
                  "percentages": [round(100 * count / n, 1) if n else None for count in bucket]}
        if q.get("time_limit_seconds"):
            result["timed_out"] = timed_out
        if kind in {"number", "slider"} and q["scale"] in {"interval", "ratio"} and n:
            result["numeric"] = {"mean": statistics.mean(valid), "median": statistics.median(valid),
                                 "sample_sd": statistics.stdev(valid) if n > 1 else None,
                                 "min": min(valid), "max": max(valid)}
        if kind == "matrix":
            result["rows"] = []
            for index, title in enumerate(q.get("rows", [])):
                row_counts = [sum(value.get(str(index)) == code for value in valid) for code in range(len(bucket))]
                result["rows"].append({"title": title, "counts": row_counts,
                    "percentages": [round(100 * count / n, 1) if n else None for count in row_counts]})
        counts.append(bucket)
        items.append(result)
    return counts, total, items


def bar_chart(title, labels, counts, percentages=None):
    """Use SVG text and fixed geometry so downloads remain editable and legible."""
    peak = max(1, *counts)
    rows = []
    y = 34
    for index, (label, count) in enumerate(zip(labels, counts)):
        lines = wrap(label, width=64, break_long_words=True) or [""]
        for line in lines:
            rows.append(f'<text x="20" y="{y}" fill="#172942" font-size="14" unicode-bidi="plaintext">{escape(line)}</text>')
            y += 18
        share = percentages[index] if percentages is not None else None
        value = f"{count} ({share:.1f}%)" if share is not None else str(count)
        rows.append(f'<rect x="20" y="{y - 7}" width="478" height="13" fill="#edf3fa"/>')
        rows.append(f'<rect x="20" y="{y - 7}" width="{round(478 * count / peak, 1)}" height="13" fill="#174fae"/>')
        rows.append(f'<text x="514" y="{y + 4}" fill="#172942" font-size="14">{value}</text>')
        y += 28
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="650" height="{y}" viewBox="0 0 650 {y}" role="img">'
           f'<title>{escape(title)}</title><rect width="650" height="{y}" fill="white"/>'
           f'<g font-family="system-ui, sans-serif">{"".join(rows)}</g></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def cronbach_alpha(rows):
    """Sample-variance coefficient for already validated complete item scores."""
    if len(rows) < 2:
        return None
    items = len(rows[0])
    total_variance = statistics.variance(map(sum, rows))
    if total_variance <= 0:
        return None
    return items / (items - 1) * (1 - sum(statistics.variance(column) for column in zip(*rows)) / total_variance)


def default_unscored_options(options):
    labels = {"unable to judge", "cannot judge", "not enough information", "insufficient information",
              "not applicable", "do not know", "don't know", "prefer not to answer", "n/a",
              "无法判断", "資訊不足", "信息不足", "不适用", "不知道", "不愿回答"}
    codes = []
    for code, option in enumerate(options):
        normalized = option.casefold().strip().replace("’", "'")
        parts = re.split(r"\s*/\s*", normalized) if normalized != "n/a" else [normalized]
        if all(part in labels for part in parts):
            codes.append(code)
    return codes


def wilson_interval(count, n):
    if not n:
        return None
    z = 1.959963984540054
    p = count / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / denominator
    return [round(100 * max(0, centre - half), 2), round(100 * min(1, centre + half), 2)]
