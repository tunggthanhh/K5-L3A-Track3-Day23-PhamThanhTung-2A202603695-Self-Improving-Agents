import shutil
import tempfile
from pathlib import Path

from harness.contracts import atomic_text, file_hash, read_json, tree_hash, write_json
from harness.registry_ops import ReleaseBlocked, smoke, smoke_label, snapshot
from tools.lock import verify as verify_lock


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    """Nhận phiên bản v1, đường dẫn biên bản gate, lock và phê duyệt tường minh."""
    if approve is not True or version != "v1":
        raise ReleaseBlocked("Release requires approve=True and version='v1'")

    if not gate_report.is_file() or not lock.is_file():
        raise ReleaseBlocked("Missing gate_report or lock file")

    workspace = lock.parent.parent
    registry = workspace / "versions"

    try:
        lock_data = verify_lock(workspace, lock)
    except Exception as exc:
        raise ReleaseBlocked(f"Lock verification failed: {exc}") from exc

    gate_data = read_json(gate_report)
    if gate_data.get("decision") != "ACCEPT" or gate_data.get("exit_code") != 0:
        raise ReleaseBlocked("Gate decision is not ACCEPT")

    if gate_data.get("lock_hash") != file_hash(lock):
        raise ReleaseBlocked("gate_report lock_hash mismatch")
    if gate_data.get("cand_hash") != lock_data.get("cand_hash"):
        raise ReleaseBlocked("gate_report cand_hash mismatch")
    if gate_data.get("prereg_hash") != lock_data.get("prereg_hash"):
        raise ReleaseBlocked("gate_report prereg_hash mismatch")

    cand_name = lock_data.get("candidate", "v1")
    cand_dir = workspace / "candidates" / cand_name
    if not cand_dir.is_dir():
        raise ReleaseBlocked(f"Candidate directory not found: {cand_dir}")

    with tempfile.TemporaryDirectory() as tmp:
        stage_dir = Path(tmp) / version
        shutil.copytree(cand_dir, stage_dir)

        mem_path = stage_dir / "memory.jsonl"
        state_path = stage_dir / "state.json"
        if not mem_path.is_file() or not state_path.is_file():
            raise ReleaseBlocked("Candidate missing memory.jsonl or state.json")

        state_data = read_json(state_path)
        state_data["memory_sha256"] = file_hash(mem_path)
        write_json(state_path, state_data)

        smoke_res = smoke(stage_dir, workspace)
        if smoke_res.get("passed") != 3 or smoke_res.get("total") != 3:
            raise ReleaseBlocked(f"Smoke test failed: {smoke_res}")

        stage_hash = tree_hash(stage_dir)
        dest_dir = registry / version
        if dest_dir.exists():
            if tree_hash(dest_dir) != stage_hash:
                raise ReleaseBlocked(f"Existing {dest_dir} has different tree_hash")
        else:
            shutil.copytree(stage_dir, dest_dir)

        write_json(registry / f"{version}.sha256.json", {"snapshot_hash": stage_hash})
        atomic_text(registry / "ACTIVE", version)

        return {
            "active": version,
            "smoke": smoke_label(smoke_res),
            "snapshot_hash": stage_hash,
        }


def rollback(to: str, registry_dir: Path) -> dict:
    """Nhận phiên bản đích và thư mục registry, trả biên bản khôi phục."""
    try:
        snap_info = snapshot(registry_dir, to)
    except Exception as exc:
        raise ReleaseBlocked(f"Invalid snapshot for {to}: {exc}") from exc

    snap_dir = registry_dir / to
    smoke_res = smoke(snap_dir)
    if smoke_res.get("passed") != 3 or smoke_res.get("total") != 3:
        raise ReleaseBlocked(f"Smoke test failed on {to}: {smoke_res}")

    active_file = registry_dir / "ACTIVE"
    current_active = active_file.read_text(encoding="utf-8").strip() if active_file.is_file() else ""
    if current_active != to:
        atomic_text(active_file, to)

    state_path = snap_dir / "state.json"
    state_data = read_json(state_path)
    return {
        "active": to,
        "smoke": smoke_label(smoke_res),
        "state_restored": True,
        "state_sha256": file_hash(state_path),
        "memory_sha256": state_data.get("memory_sha256", ""),
    }
