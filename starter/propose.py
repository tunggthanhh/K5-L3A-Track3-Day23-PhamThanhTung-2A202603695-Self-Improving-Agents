import json
import shutil
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content."""
    if max_cards < 0:
        raise ValueError("max_cards must be >= 0")

    for c in clusters:
        if c.get("split") != "dev":
            raise ValueError("Only dev clusters are allowed")

    limit = min(3, max_cards)
    cards = []
    for c in clusters[:limit]:
        events = []
        for ev in c.get("evidence", []):
            if ev.get("split") != "dev":
                raise ValueError("Only dev evidence is allowed")
            raw_ev = ev.get("event", {})
            events.append({k: raw_ev[k] for k in ("suite", "passed", "attempt", "failed_tags") if k in raw_ev})
        cards.append(
            {
                "key": c.get("key"),
                "count": len(c.get("task_ids", [])),
                "events": events,
            }
        )

    config: dict[str, str] = {}
    sp = config_dir / "system_prompt.md"
    if sp.is_file():
        config["system_prompt.md"] = sp.read_text(encoding="utf-8")
    skills_dir = config_dir / "skills"
    if skills_dir.is_dir():
        for skill in sorted(skills_dir.glob("*.md")):
            config[f"skills/{skill.name}"] = skill.read_text(encoding="utf-8")
    mem = config_dir / "memory.jsonl"
    if mem.is_file():
        config["memory.jsonl"] = mem.read_text(encoding="utf-8")

    payload = {"split": "dev", "cards": cards, "config": config}
    return [
        {
            "role": "system",
            "content": "Propose one safe configuration change based on dev failure clusters.",
        },
        {
            "role": "user",
            "content": json.dumps(payload, ensure_ascii=False),
        },
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir."""
    if out_dir.exists():
        raise ValueError("Candidate directory already exists")
    if not proposal.content or not proposal.content.strip():
        raise ValueError("Empty proposal content")

    shutil.copytree(base_dir, out_dir)
    target = out_dir / proposal.target_file

    if proposal.change_type == "edit_prompt":
        before = target.read_text(encoding="utf-8") if target.is_file() else ""
        after = proposal.content
        if after == before:
            raise ValueError("No change in prompt")
        target.write_text(after, encoding="utf-8")
    elif proposal.change_type == "add_skill":
        if target.exists():
            raise ValueError("Skill already exists")
        target.parent.mkdir(parents=True, exist_ok=True)
        before = ""
        after = proposal.content
        target.write_text(after, encoding="utf-8")
    elif proposal.change_type == "add_memory":
        before = target.read_text(encoding="utf-8") if target.is_file() else ""
        sep = "" if (not before or before.endswith("\n")) else "\n"
        addition = proposal.content if proposal.content.endswith("\n") else proposal.content + "\n"
        after = before + sep + addition
        target.write_text(after, encoding="utf-8")
    else:
        raise ValueError(f"Unsupported change_type: {proposal.change_type}")

    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
