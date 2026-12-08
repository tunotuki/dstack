"""Summarize one junior session from Claude Code's stream-json transcript.

Usage: python transcript.py transcript.jsonl > session.json

Reports which skills the session invoked (the Skill tool) or read (Read, or a
Bash command on a file under skills/ or playbooks/), whether it opened
de-mode and the Guided path playbook, which Noise skills it loaded (the
coverage matrix's Noise class), the subagents it started and their models,
tool-call counts, turns, duration, and the reported cost.
"""
import collections
import json
import re
import sys

# A skill file opened through Bash (cat, sed -n, head ...) counts as read too.
SKILL_PATH = re.compile(r"/skills/([a-z0-9][a-z0-9-]*)/")
PLAYBOOK_PATH = re.compile(r"/playbooks/([A-Za-z0-9_.-]+\.md)")

# docs/coverage-matrix.md, "Skill classification", class Noise.
NOISE = {
    "automate-me", "bro", "create-formal-verification-skill", "ketchup", "ketchup-video",
    "maintain-formal-verification-skill", "principle-exhaust-the-design-space", "reflect",
    "reframe", "sharpen", "statechart", "thermo-nuclear-code-quality-review", "thermos",
    "typescript-best-practices", "what-did-i-get-done",
}


def bare(skill):
    return skill.split(":", 1)[-1].strip().lstrip("/")


def main(path):
    skills, reads, agents, tools, models = [], [], [], collections.Counter(), collections.Counter()
    result, init, hook = {}, {}, False
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            t = ev.get("type")
            if t == "system" and ev.get("subtype") == "init":
                init = {"model": ev.get("model"), "claude_code_version": ev.get("claude_code_version"),
                        "plugins": [p.get("name") for p in ev.get("plugins", [])],
                        "skills_available": len(ev.get("skills", []))}
            if t == "system" and "hook" in str(ev.get("subtype", "")) and "dstack" in json.dumps(ev):
                hook = True
            if t == "result":
                result = {k: ev.get(k) for k in ("subtype", "is_error", "num_turns", "duration_ms", "total_cost_usd")}
            if t not in ("assistant", "user"):
                continue
            msg = ev.get("message") or {}
            if t == "assistant" and msg.get("model"):
                models[("sub:" if ev.get("parent_tool_use_id") else "main:") + msg["model"]] += 1
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            for part in content:
                if t == "user" and part.get("type") == "text" and "dstack:de-mode" in part.get("text", ""):
                    hook = True
                if part.get("type") != "tool_use":
                    continue
                name, inp = part.get("name"), part.get("input") or {}
                tools[name] += 1
                if name == "Skill":
                    skills.append(bare(inp.get("skill", inp.get("command", ""))))
                elif name == "Read":
                    reads.append(inp.get("file_path", ""))
                elif name == "Bash":
                    cmd = inp.get("command", "")
                    reads += [f"/skills/{s}/" for s in SKILL_PATH.findall(cmd)]
                    reads += [f"/playbooks/{p}" for p in PLAYBOOK_PATH.findall(cmd)]
                elif name in ("Agent", "Task"):
                    agents.append({"subagent_type": inp.get("subagent_type"), "model": inp.get("model")})
    read_skills = sorted({p.split("/skills/")[1].split("/")[0] for p in reads if "/skills/" in p})
    loaded = sorted(set(skills) | set(read_skills))
    out = {
        "init": init,
        "result": result,
        "hook_context_seen": hook,
        "skills_invoked": skills,
        "skills_read": read_skills,
        "de_mode": "de-mode" in loaded,
        "junior_path_opened": any(p.endswith(("playbooks/guided-path.md", "playbooks/junior-path.md")) for p in reads),  # junior-path.md: the old name, so old transcripts still grade
        "playbooks_opened": sorted({p.rsplit("/", 1)[1] for p in reads if "/playbooks/" in p}),
        "noise_loaded": sorted(set(loaded) & NOISE),
        "agents": agents,
        "models": dict(models),
        "tool_calls": dict(tools),
    }
    json.dump(out, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main(sys.argv[1])
