import math

# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ."""
    tasks = lock.get("tasks")
    if not isinstance(tasks, dict) or not tasks:
        raise EvidenceError("Lock missing tasks map")

    expected_ids = set(tasks.keys())
    if len(base) != len(expected_ids) or len(cand) != len(expected_ids):
        raise EvidenceError("Trace length does not match lock tasks")

    def _validate_branch(rows: list[dict], expected_version: str, expected_cfg_hash: str) -> dict[str, dict]:
        by_id: dict[str, dict] = {}
        for row in rows:
            try:
                TraceRow.from_dict(row)
            except Exception as exc:
                raise EvidenceError(f"Invalid trace row: {exc}") from exc

            tid = row.get("task_id")
            if tid not in expected_ids:
                raise EvidenceError(f"Unexpected task_id: {tid}")
            if tid in by_id:
                raise EvidenceError(f"Duplicate task_id: {tid}")
            if row.get("split") != "val":
                raise EvidenceError(f"Invalid split: {row.get('split')}")
            if row.get("version") != expected_version:
                raise EvidenceError(f"Invalid version: {row.get('version')}")
            if row.get("config_hash") != expected_cfg_hash:
                raise EvidenceError("config_hash mismatch")
            if row.get("evaluator_hash") != lock.get("evaluator_hash"):
                raise EvidenceError("evaluator_hash mismatch")
            if row.get("budget_hash") != lock.get("budget_hash"):
                raise EvidenceError("budget_hash mismatch")
            if row.get("lock_hash") != lock.get("lock_hash"):
                raise EvidenceError("lock_hash mismatch")

            tinfo = tasks[tid]
            if row.get("task_hash") != tinfo.get("sha256"):
                raise EvidenceError(f"task_hash mismatch for {tid}")
            if row.get("family") != tinfo.get("family"):
                raise EvidenceError(f"family mismatch for {tid}")
            if row.get("protected") != tinfo.get("protected"):
                raise EvidenceError(f"protected mismatch for {tid}")

            call_ids = (row.get("usage") or {}).get("call_ids")
            if not isinstance(call_ids, list) or not (1 <= len(call_ids) <= 3) or len(set(call_ids)) != len(call_ids):
                raise EvidenceError(f"Invalid usage.call_ids for {tid}")

            by_id[tid] = row

        if set(by_id.keys()) != expected_ids:
            raise EvidenceError("Missing task_ids in branch")
        return by_id

    base_map = _validate_branch(base, "v0", lock.get("base_hash", ""))
    cand_map = _validate_branch(cand, "v1", lock.get("cand_hash", ""))

    # Check shared (mode, model, seed, run_id)
    first = base[0]
    ref = (first.get("mode"), first.get("model"), first.get("seed"), first.get("run_id"))
    for row in base + cand:
        cur = (row.get("mode"), row.get("model"), row.get("seed"), row.get("run_id"))
        if cur != ref:
            raise EvidenceError("Mismatched (mode, model, seed, run_id) across traces")

    # Check pair_order
    for i, tid in enumerate(sorted(expected_ids)):
        b_order = base_map[tid].get("pair_order")
        c_order = cand_map[tid].get("pair_order")
        if i % 2 == 0:
            if b_order != 2 * i or c_order != 2 * i + 1:
                raise EvidenceError(f"Invalid pair_order at {tid}")
        else:
            if c_order != 2 * i or b_order != 2 * i + 1:
                raise EvidenceError(f"Invalid pair_order at {tid}")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp."""
    base_map = {r["task_id"]: bool(r["passed"]) for r in base}
    cand_map = {r["task_id"]: bool(r["passed"]) for r in cand}

    n11 = b = c = n00 = c_protected = 0
    flips = []

    for tid in sorted(base_map.keys()):
        bp = base_map[tid]
        cp = cand_map[tid]
        if bp and cp:
            n11 += 1
        elif not bp and cp:
            b += 1
            flips.append({"task_id": tid, "base": bp, "cand": cp, "protected": tid in protected})
        elif bp and not cp:
            c += 1
            if tid in protected:
                c_protected += 1
            flips.append({"task_id": tid, "base": bp, "cand": cp, "protected": tid in protected})
        else:
            n00 += 1

    return {
        "n11": n11,
        "b": b,
        "c": c,
        "n00": n00,
        "c_protected": c_protected,
        "flips": flips,
    }


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía."""
    if isinstance(b, bool) or isinstance(c, bool) or not isinstance(b, int) or not isinstance(c, int):
        raise ValueError("b and c must be integers")
    if b < 0 or c < 0:
        raise ValueError("b and c must be non-negative")
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do."""
    reasons: list[str] = []

    net_gain = stats.get("b", 0) - stats.get("c", 0)
    if net_gain < prereg["min_net_gain"]:
        reasons.append(f"Lợi ích ròng {net_gain} nhỏ hơn ngưỡng {prereg['min_net_gain']}")

    if stats.get("c", 0) > prereg["max_broken"]:
        reasons.append(f"Số bài hỏng mới {stats.get('c', 0)} vượt ngưỡng {prereg['max_broken']}")

    if stats.get("c_protected", 0) > prereg["max_protected_broken"]:
        reasons.append(
            f"Số bài protected hỏng {stats.get('c_protected', 0)} vượt ngưỡng {prereg['max_protected_broken']}"
        )

    if prereg.get("require_significance") and stats.get("p_value", 1.0) > prereg["alpha"]:
        reasons.append(f"p_value {stats.get('p_value', 1.0):.4f} lớn hơn alpha {prereg['alpha']}")

    tok_inc = stats.get("token_increase_pct", stats.get("token_change_pct", 0.0))
    if tok_inc > prereg["max_token_increase_pct"]:
        reasons.append(
            f"Tăng token {tok_inc}% vượt ngưỡng {prereg['max_token_increase_pct']}%"
        )

    crit = stats.get("critical", stats.get("critical_count", 0))
    if crit > prereg["max_critical"]:
        reasons.append(f"Lỗi nghiêm trọng {crit} vượt ngưỡng {prereg['max_critical']}")

    if reasons:
        return ("REJECT", reasons)
    return ("ACCEPT", [])
