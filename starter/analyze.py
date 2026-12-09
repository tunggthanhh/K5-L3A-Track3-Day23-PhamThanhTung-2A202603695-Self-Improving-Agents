import json
from dataclasses import dataclass


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    rows: list[dict] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            row = json.loads(stripped)
            if not isinstance(row, dict) or row.get("split") != "dev":
                raise SplitError("Trace row missing or non-dev split")
            rows.append(row)
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("min_size must be >= 1")

    grouped: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("split") != "dev":
            raise SplitError("Trace row missing or non-dev split")
        if row.get("passed"):
            continue
        family = row.get("family")
        failed_tags = row.get("failed_tags") or []
        if not family or not failed_tags:
            continue
        key = f"{family}:{failed_tags[0]}"
        task_id = row.get("task_id")
        if not task_id:
            continue

        entry = grouped.setdefault(key, {"task_ids": [], "seen": set(), "evidence": []})
        if task_id not in entry["seen"]:
            entry["seen"].add(task_id)
            entry["task_ids"].append(task_id)
        for event in row.get("events") or []:
            if isinstance(event, dict) and event.get("type") == "test_result":
                entry["evidence"].append({"task_id": task_id, "split": "dev", "event": event})

    clusters: list[Cluster] = []
    for key in sorted(grouped.keys()):
        entry = grouped[key]
        if len(entry["task_ids"]) >= min_size and len(entry["evidence"]) >= 2:
            clusters.append(
                Cluster(
                    key=key,
                    task_ids=entry["task_ids"],
                    evidence=entry["evidence"],
                    hypothesis="",
                    split="dev",
                )
            )
    clusters.sort(key=lambda c: (-len(c.task_ids), c.key))
    return clusters
