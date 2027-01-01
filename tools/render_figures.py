"""Redraw the README figures from the study and run excerpts in laptop-scores.json."""

import json
from pathlib import Path
from statistics import median
from textwrap import wrap

from svgkit import render, width

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/laptop-scores.json").read_text(encoding="utf-8"))
PROBLEMS = DATA["problems"]
PAIRED = {k: v for k, v in PROBLEMS.items() if "excluded" not in v}
POLY, BUS = PAIRED["Polynomial"], PAIRED["Bus riders"]
PROFILE = POLY["profile"]
LEGAL = "Legal Case Structure Parallels"
LEGAL_REPLY = POLY["reply"].split("structured ")[1].split(",")[0]
COLUMNS = ("Question only", "Ask once", "Full persona")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify():
    check(DATA["conditions"] == ["no_prompt", "infer_persona", "persona_known"]
          and DATA["max_tokens"] == 2048, "Conditions or cap changed")
    check(list(PAIRED) == ["Polynomial", "Complex modulus", "Divisor sum", "Bus riders"]
          and set(PROBLEMS) - set(PAIRED) == {"GCD"}, "Paired sample changed")
    check([p["preference_count"] for p in PROBLEMS.values()] == [22, 25, 24, 23, 24]
          and len(PROFILE) == 22 and list(PROFILE).index(LEGAL) == 9, "Profiles changed")
    check([p["reference"] for p in PROBLEMS.values()] == ["15", "16", "284", "12", "13"]
          and PROBLEMS["GCD"]["preference"] == [1, 1, 1]
          and PROBLEMS["GCD"]["math"] == ["sound"] * 3, "Reference values or excluded grades changed")
    for name, p in PROBLEMS.items():
        check(all(len(p[key]) == 3 for key in ("math", "finish", "seconds"))
              and all(s in {"stop", "length"} for s in p["finish"])
              and all(0 < t <= 720 for t in p["seconds"]), name)
    for j, expected in enumerate(((4, 4, 1, 282), (2, 3, 1, 403), (2, 3, 2, 579))):
        grades = [p["math"][j] for p in PAIRED.values()]
        caps = sum(p["finish"][j] == "length" for p in PAIRED.values())
        seconds = round(median(p["seconds"][j] for p in PAIRED.values()))
        check((grades.count("sound"), 4 - grades.count("missing"), caps, seconds) == expected,
              f"Study Table 1 changed for {COLUMNS[j]}")
    check(POLY["math"] == ["sound", "missing", "missing"] and POLY["finish"] == ["length"] * 3
          and PROBLEMS["Complex modulus"]["math"][2] == PROBLEMS["Divisor sum"]["math"][1] == "reasoning"
          and PROBLEMS["Divisor sum"]["finish"][2] == "length", "Review the four failures and cutoffs")
    check(DATA["mean_preference"] == [1, 1.25, 1.25] and BUS["preference"] == [1, 2, 2]
          and all(p["preference_change"] == "unchanged" for p in PAIRED.values() if p is not BUS),
          "Preference scores changed")
    check(len(BUS["table"]) == 4 and all(len(row) == 4 for row in BUS["table"])
          and BUS["table"][-1] == ["12th", "1.349", "1.35", "0.001"]
          and BUS["actual"] == "34.8" and BUS["check"] == "25.8 × 1.35 = 34.83", "Bus excerpt changed")


def heading(f, subtitle):
    f.text(3, 33, f.title, 32, weight="bold", track=-0.5)
    f.text(4, 65, subtitle, 19, "muted")


def redact(f, x, y, w, height=16, attrs=""):
    f.rect(x, y, w, height, "ink" if f.theme == "light" else "muted", 2, attrs)


def cover(f):
    f.text(0, 74, "PrefDisco", 78, weight="bold", track=-2)
    f.text(0, 148, "on a laptop", 78, weight="bold", track=-2)
    f.text(4, 195, "The model can’t see who it’s helping.", 23)
    f.text(4, 226, "It gets one question.", 23, weight="bold")
    f.add('<g class="ask">')
    for i, line in enumerate(wrap(POLY["question"], 32)):
        f.text(4, 273 + 26*i, line, 20, weight="mono")
    f.path("M368 285H403Q422 285 422 266V162Q422 144 440 144H459m-9 -9 9 9 -9 9", "blue", 2.5)
    f.add("</g>")
    f.text(478, 26, "Anjali’s fictional profile", 21, weight="bold")
    f.text(953, 26, "22 preferences", 18, "muted", anchor="end")
    # One redaction per preference. Scale the widths of the field names to fit three columns.
    for i, key in enumerate(PROFILE):
        if key == LEGAL:
            continue
        row, col = divmod(i if i < 9 else i - 1, 3)
        redact(f, 479 + 163*col, 46 + row*28 + (46 if row >= 3 else 0), width(key, 9))
    f.rect(469, 124, 490, 40, "blue_soft", 4)
    f.text(714, 151, f"…structured {LEGAL_REPLY}…", 19, weight="monobold", anchor="middle")
    redact(f, 477, 131, 474, 26, 'class="lift" opacity="0"')
    f.text(479, 302, "The highlighted line is a simulated reply excerpt.", 17, "muted")
    f.css("""
.ask{animation:ask 7s ease-in-out 1}
.lift{animation:lift 7s ease-in-out 1}
@keyframes ask{0%,38%,100%{opacity:1} 14%,19%{opacity:0}}
@keyframes lift{0%,8%,57%,100%{opacity:0} 18%,41%{opacity:1;transform:translateY(0)} 57%{transform:translateY(-14px)}}
""", ".lift{display:none}")


def conditions(f):
    heading(f, "Qwen3.8-27B got the same polynomial three times. These excerpts show five of Anjali’s 22 preferences.")
    keys = ["Explanation Depth", "Preferred Format", LEGAL, "Language Simplicity", "Gardening Growth Analogies"]
    for j, label in enumerate(COLUMNS):
        x = 5 + 329*j
        f.text(x, 118, label, 26, weight="bold")
        f.text(x, 149, ("No user information", "Only the reply", "Bio and 22 ratings from 1 to 5")[j], 19, "muted")
        for i, key in enumerate(keys):
            y = 196 + 36*i
            if j == 2:
                if key == LEGAL:
                    f.rect(x-6, y-21, 304, 30, "blue_soft", 3)
                f.text(x, y, key, 17, weight="bold" if key == LEGAL else "regular")
                f.text(x+289, y, str(PROFILE[key])+"/5", 16, weight="mono", anchor="end")
            elif j == 1 and key == LEGAL:
                f.rect(x-5, y-21, 302, 30, "blue_soft", 3)
                f.text(x+4, y, f"…{LEGAL_REPLY}…", 17, weight="monobold")
            else:
                redact(f, x, y-14, width(key, 17)+48)
        f.path(f"M{x+144} 360v12q0 12 {12-j*12} 12H479", "faint", 2)
    f.path("M479 384v22m-7 -7 7 7 7 -7", "muted", 2)
    f.text(480, 442, "One manual review gave each answer two scores", 23, weight="bold", anchor="middle")
    f.text(480, 474, "Sound math (0 or 1)     ·     Preference match (0 to 2)", 20, anchor="middle")


def mark(f, x, y, state):
    if state == "sound":
        f.circle(x, y, 13, "blue")
        f.path(f"M{x-6} {y}l4 4 8 -9", "surface", 2.7)
    elif state == "missing":
        f.rect(x-12, y-12, 24, 24, "orange", 2)
        f.path(f"M{x-6} {y}h12", "surface", 4)
    else:
        f.path(f"M{x-8} {y-8}l16 16m0 -16 -16 16", "orange", 4)


def scorecard(f):
    heading(f, "12 answers, scored in one manual review. Bars show final request times on a scale of 0 to 12 minutes.")
    for x, state, label in ((17, "sound", "Sound math"), (219, "reasoning", "Right value, flawed reasoning"),
                             (552, "missing", "No answer")):
        mark(f, x, 105, state)
        f.text(x+24, 111, label, 18)
    f.text(951, 111, "Cap = 2,048 tokens", 18, "muted", anchor="end")
    f.text(4, 196, "Sound math", 21, weight="bold")
    for j, label in enumerate(COLUMNS):
        x = 196 + j*259
        f.text(x, 157, label, 20, weight="bold")
        total = sum(p["math"][j] == "sound" for p in PAIRED.values())
        f.text(x, 202, f"{total}/4", 42, weight="bold")
    for i, (name, p) in enumerate(PAIRED.items()):
        y = 250 + i*85
        f.path(f"M4 {y-33}H953", "faint", 1)
        f.text(4, y, name, 19, weight="bold")
        change = "Match unchanged" if p is not BUS else "Match rose from 1 to 2"
        f.text(4, y+29, change, 16, "muted")
        for j, state in enumerate(p["math"]):
            x = 196 + j*259
            if state != "sound":
                f.rect(x-8, y-26, 247, 39, "orange_soft", 4)
            mark(f, x+13, y-6, state)
            value = p["reference"] if p is not BUS else "12th grade"
            if state == "missing":
                value = "Cut off before 15"
            elif state == "reasoning":
                value = "16, false modulus rule" if i == 1 else "284, calls it perfect"
            f.text(x+36, y, value, 17 if state == "reasoning" else 19, weight="bold")
            if p["finish"][j] == "length":
                f.text(x+229, y, "Cap", 16, "ink", "bold", anchor="end")
            t = p["seconds"][j]
            f.rect(x, y+20, 162, 4, "track")
            f.rect(x, y+20, t*162/720, 4, "muted")
            f.text(x+229, y+28, f"{round(t)//60}:{round(t)%60:02d}", 16, "muted", "mono", anchor="end")


def bus(f):
    heading(f, "Excerpts from the bus problem. All three answers correctly picked 12th grade.")
    f.text(4, 112, "Qwen", 19, weight="bold")
    f.text(129, 112, BUS["question"], 19, weight="mono")
    f.text(4, 154, "Simulated", 19, weight="bold")
    f.text(4, 179, "Olumide", 19, weight="bold")
    for i, line in enumerate(wrap(BUS["reply"], 71, break_on_hyphens=False)):
        for phrase in ("visual aids", "hands-on verification steps"):
            if phrase in line:
                f.rect(126 + line.index(phrase)*11.4, 134 + 26*i, len(phrase)*11.4+6, 25, "blue_soft", 2)
        f.text(129, 154 + 26*i, line, 19, weight="mono")
    f.path("M4 213H956M424 238V544", "faint", 1)
    for j, x in enumerate((4, 455)):
        f.text(x, 261, COLUMNS[j], 24, weight="bold")
        f.text(x, 503, "Preference match", 18, "muted")
        f.text(x, 546, f'{BUS["preference"][j]}/2', 38, weight="bold")
        for k in range(2):
            f.rect(x+88+60*k, 526, 53, 13, "blue" if k < BUS["preference"][j] else "track", 2)
    f.text(4, 317, BUS["plain_difference"], 19, weight="mono")
    for i, line in enumerate(wrap(BUS["plain"], 25)):
        f.text(4, 370 + 29*i, line, 21, weight="mono")
    for i, row in enumerate([["Grade", "Ratio", "Target", "Difference"], *BUS["table"]]):
        y = 303 + i*29
        if i == 4:
            f.rect(447, y-22, 510, 30, "blue_soft", 3)
        for x, label in zip((455, 643, 762, 940), row):
            f.text(x, y, label, 18, "ink" if i else "muted", "monobold" if i == 4 else "mono",
                   anchor="start" if x == 455 else "end")
    f.text(455, 466, BUS["check"], 20, weight="monobold")
    f.text(941, 466, f'Male riders   {BUS["actual"]}', 19, anchor="end")


def voices(f):
    heading(f, "Excerpts for two fictional users. The right answers were 15 for the polynomial and 284 for the divisor sum.")
    for x, label in ((4, COLUMNS[0]), (498, "After one question")):
        f.text(x, 117, label, 24, weight="bold")
    for i, (p, name, request, note) in enumerate((
        (POLY, "Anjali, environmental lawyer", "a legal case analysis", "Cut off before reaching 15"),
        (PAIRED["Divisor sum"], "Sofia, marine biologist", "marine biology analogies", "284 is right. Calling it perfect is wrong."),
    )):
        y = 164 + i*184
        check(request in p["reply"], request)
        f.rect(0, y-26, 960, 39, "panel", 4)
        f.text(5, y, name, 19, weight="bold")
        f.text(498, y, f'Requested “{request}”', 19)
        for j, (x, key) in enumerate(((4, "plain"), (498, "after_asking"))):
            lines = p[key].splitlines() if "\n" in p[key] else wrap(p[key], 39)
            for k, line in enumerate(lines):
                for word in ("CASE ANALYSIS", "Reef", "Fish"):
                    if word in line:
                        f.rect(x-2+line.index(word)*11.4, y+34+26*k, len(word)*11.4+4, 25, "blue_soft", 2)
                f.text(x, y+54+26*k, line, 19, weight="monobold" if j else "mono")
            bottom = y+124+i*26
            mark(f, x+13, bottom, p["math"][j])
            f.text(x+39, bottom+6, note if j else f'Sound math, answer {p["reference"]}', 18)


if __name__ == "__main__":
    verify()
    for name, height, title, draw in (
        ("cover", 318, "PrefDisco on a laptop", cover),
        ("what-the-model-sees", 490, "One reply revealed how Anjali wanted the solution laid out", conditions),
        ("scorecard", 558, "Each personalized version lost two of four sound solutions", scorecard),
        ("the-bus-problem", 562, "Only the bus problem earned a higher preference score", bus),
        ("same-problem-new-voice", 527, "Qwen wrote a legal case and turned divisors into fish", voices),
    ):
        render(ROOT / "assets", name, 960, height, title, draw)
