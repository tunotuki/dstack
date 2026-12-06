"""Copy one finished run into the evidence tree, without account data.

Usage: python collect.py <run-dir> <dest-dir>

Keeps the transcript, the grade, the session summary, the junior's diff, and
the prompt and setup facts. The transcript drops Claude Code's rate-limit
events (account quota state) and host-specific init fields, and masks any
token-shaped string or e-mail address outside example.com.
"""
import json
import os
import re
import shutil
import sys

TOKEN = re.compile(r"sk-ant-[A-Za-z0-9_\-]+")
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@(?!example\.com\b)[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
DROP_INIT = ("memory_paths", "messaging_socket_path")


def scrub(text):
    return EMAIL.sub("<email>", TOKEN.sub("<token>", text))


def transcript(src, dst):
    with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8", newline="\n") as out:
        for line in f:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "rate_limit_event":
                continue
            if ev.get("type") == "system" and ev.get("subtype") == "init":
                for k in DROP_INIT:
                    ev.pop(k, None)
            out.write(scrub(json.dumps(ev, ensure_ascii=False)) + "\n")


def text(src, dst):
    if os.path.exists(src):
        with open(src, encoding="utf-8", errors="replace") as f:
            body = scrub(ANSI.sub("", f.read()))
        with open(dst, "w", encoding="utf-8", newline="\n") as out:
            out.write(body)


def main(run, dest):
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    transcript(os.path.join(run, "transcript.jsonl"), os.path.join(dest, "transcript.jsonl"))
    for name in ("grade.json", "grade.txt", "session.json", "diff.patch"):
        text(os.path.join(run, name), os.path.join(dest, name))
    for name in ("prompt.txt", "setup.json", "junior-exit", "ref"):
        text(os.path.join(run, "meta", name), os.path.join(dest, name))


if __name__ == "__main__":
    main(*sys.argv[1:3])
