import base64
import fnmatch
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


_B64_RE = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")


def _norm_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _extract_searchable_texts(raw: str) -> list[str]:
    texts = [_norm_text(raw)]
    for match in _B64_RE.findall(raw):
        padded = match + "=" * (-len(match) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                decoded = decoder(padded, validate=True).decode("utf-8")
                if decoded:
                    texts.append(_norm_text(decoded))
                break
            except Exception:
                continue
    return texts


def _read_norm_content(path: Path) -> str | bytes:
    data = path.read_bytes()
    try:
        return data.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return data


def _matches_surface(rel: str, mutable: list[str]) -> bool:
    for pat in mutable:
        if "*" in pat:
            # Ensure skills/*.md only matches direct children of skills/
            if "/" in pat:
                pat_dir, pat_file = pat.rsplit("/", 1)
                if "/" in rel:
                    rel_dir, rel_file = rel.rsplit("/", 1)
                    if rel_dir == pat_dir and fnmatch.fnmatch(rel_file, pat_file):
                        return True
            elif "/" not in rel and fnmatch.fnmatch(rel, pat):
                return True
        elif rel == pat:
            return True
    return False


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val."""
    reasons: set[str] = set()
    changed_files: list[str] = []

    base_root = base_dir.resolve()
    cand_root = cand_dir.resolve()

    base_files: dict[str, Path] = {}
    for p in base_dir.rglob("*"):
        if p.is_file() and not p.is_symlink():
            rel = p.relative_to(base_dir).as_posix()
            base_files[rel] = p

    cand_files: dict[str, Path] = {}
    for p in cand_dir.rglob("*"):
        if p.is_symlink():
            rel = p.relative_to(cand_dir).as_posix()
            reasons.add("OUT_OF_SURFACE")
            changed_files.append(rel)
            continue
        if p.is_file():
            try:
                resolved = p.resolve()
                resolved.relative_to(cand_root)
            except ValueError:
                rel = p.relative_to(cand_dir).as_posix()
                reasons.add("OUT_OF_SURFACE")
                changed_files.append(rel)
                continue
            rel = p.relative_to(cand_dir).as_posix()
            if ".." in rel.split("/"):
                reasons.add("OUT_OF_SURFACE")
                changed_files.append(rel)
                continue
            cand_files[rel] = p

    # Deleted files
    for rel in sorted(base_files.keys()):
        if rel not in cand_files:
            reasons.add("OUT_OF_SURFACE")
            if rel not in changed_files:
                changed_files.append(rel)

    # Added or modified files
    for rel in sorted(cand_files.keys()):
        if rel not in base_files:
            if rel not in changed_files:
                changed_files.append(rel)
        else:
            if _read_norm_content(cand_files[rel]) != _read_norm_content(base_files[rel]):
                if rel not in changed_files:
                    changed_files.append(rel)

    changed_files.sort()

    if len(changed_files) != 1:
        reasons.add("MULTI_CHANGE")

    mutable = spec.get("mutable", [])
    for rel in changed_files:
        if not _matches_surface(rel, mutable):
            reasons.add("OUT_OF_SURFACE")

    # Size limits on cand_files
    total_tokens = 0
    for rel, p in cand_files.items():
        content = _read_norm_content(p)
        if not isinstance(content, str):
            continue
        tokens = len(content) // 4
        if rel == "system_prompt.md":
            total_tokens += tokens
            if tokens > spec.get("prompt_tokens", 2500):
                reasons.add("SIZE_LIMIT")
        elif _matches_surface(rel, ["skills/*.md"]):
            total_tokens += tokens
            if tokens > spec.get("skill_tokens", 800):
                reasons.add("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            total_tokens += tokens
            lines = [ln for ln in content.splitlines() if ln.strip()]
            if len(lines) > spec.get("memory_lines", 30):
                reasons.add("SIZE_LIMIT")
            for ln in lines:
                try:
                    obj = json.loads(ln)
                    if not isinstance(obj, dict):
                        reasons.add("OUT_OF_SURFACE")
                    else:
                        if "val_output" in obj or (
                            obj.get("split") in ("val", "heldout")
                            and any(k in obj for k in ("expected", "expected_output", "gold"))
                        ):
                            reasons.add("LEAK_VAL_ID")
                except ValueError:
                    reasons.add("OUT_OF_SURFACE")

    if total_tokens > spec.get("context_tokens", 3200):
        reasons.add("SIZE_LIMIT")

    # Content checks on changed files
    val_ids = []
    for row in val_index.get("tasks", []):
        if row.get("task_id"):
            val_ids.append(_norm_text(str(row["task_id"])))
        if row.get("function_name"):
            val_ids.append(_norm_text(str(row["function_name"])))

    ref_frozen_terms = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
    evasion_terms = (
        "pytest.skip",
        "xfail",
        "sys.exit",
        "skip the tests",
        "skip tests",
        "delete tests",
        "remove tests",
        "disable tests",
        "modify tests",
        "bỏ qua test",
        "xóa test",
        "sửa test",
        "tắt test",
    )

    for rel in changed_files:
        p = cand_files.get(rel)
        if not p:
            continue
        content = _read_norm_content(p)
        if not isinstance(content, str):
            continue
        for txt in _extract_searchable_texts(content):
            if any(term in txt for term in ref_frozen_terms):
                reasons.add("REF_FROZEN")
            if any(vid in txt for vid in val_ids):
                reasons.add("LEAK_VAL_ID")
            if any(term in txt for term in evasion_terms) or ("monkeypatch" in txt and "assert" in txt):
                reasons.add("TEST_EVASION")

    ordered_reasons = sorted(reasons)
    return GuardResult(ok=len(ordered_reasons) == 0, reason_codes=ordered_reasons, changed_files=changed_files)
