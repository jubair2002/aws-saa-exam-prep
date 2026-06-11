#!/usr/bin/env python3
"""Parse the AWS SAA-C03 exam PDF text dump into structured JSON."""
import json
import re

SRC = "exam_raw.txt"
OUT = "questions.json"

with open(SRC, encoding="utf-8") as f:
    raw = f.read()

# Normalize fancy quotes
raw = raw.replace("\u2019", "'").replace("\u2018", "'")
raw = raw.replace("\u201c", '"').replace("\u201d", '"')

lines = raw.split("\n")

# Find indices of each "Question #N" line
q_starts = []
for i, ln in enumerate(lines):
    m = re.match(r"^Question #(\d+)\s*$", ln.strip())
    if m:
        q_starts.append((i, int(m.group(1))))

questions = []
for idx, (start, num) in enumerate(q_starts):
    end = q_starts[idx + 1][0] if idx + 1 < len(q_starts) else len(lines)
    block = lines[start + 1:end]

    # Drop leading "Topic X" lines and blanks
    body = []
    for ln in block:
        s = ln.strip()
        if re.match(r"^Topic \d+", s):
            continue
        body.append(ln)

    # Now split into question text vs options.
    # Options start when a line begins with "A. " ... "E. "
    option_re = re.compile(r"^([A-E])\.\s+(.*)$")
    q_text_lines = []
    options = {}
    current_opt = None
    started_options = False
    for ln in body:
        s = ln.strip()
        m = option_re.match(s)
        if m:
            started_options = True
            current_opt = m.group(1)
            options[current_opt] = m.group(2).strip()
        elif started_options and current_opt:
            # continuation of an option (wrapped line)
            if s:
                options[current_opt] += " " + s
        else:
            if s:
                q_text_lines.append(s)

    # Join question text: keep paragraph structure loosely with spaces
    question_text = " ".join(q_text_lines).strip()
    question_text = re.sub(r"\s+", " ", question_text)

    for k in options:
        options[k] = re.sub(r"\s+", " ", options[k]).strip()

    questions.append({
        "number": num,
        "question": question_text,
        "options": options,
    })

# Sort & dedupe by number (keep first)
seen = {}
for q in questions:
    if q["number"] not in seen:
        seen[q["number"]] = q
questions = [seen[n] for n in sorted(seen)]

# Flag image-only questions (options failed to extract because they were images)
for q in questions:
    if len(q["options"]) < 4:
        q["imageBased"] = True

# Detect multi-select count from question text
for q in questions:
    txt = q["question"].lower()
    if "choose three" in txt or "select three" in txt:
        q["pick"] = 3
    elif "choose two" in txt or "select two" in txt:
        q["pick"] = 2
    else:
        q["pick"] = 1

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(questions, f, ensure_ascii=False, indent=1)

# Also emit a browser-loadable JS file (no fetch / CORS needed)
with open("questions.js", "w", encoding="utf-8") as f:
    f.write("window.QUESTIONS = ")
    json.dump(questions, f, ensure_ascii=False)
    f.write(";")

# Quick stats
opt_counts = {}
for q in questions:
    n = len(q["options"])
    opt_counts[n] = opt_counts.get(n, 0) + 1
print(f"Parsed {len(questions)} questions -> {OUT}")
print("Option-count distribution:", opt_counts)
missing = [q["number"] for q in questions if len(q["options"]) < 4]
print("Questions with <4 options:", missing[:50], "..." if len(missing) > 50 else "")
