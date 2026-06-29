from __future__ import annotations

from pathlib import Path

from .patch_store import save_model_response
from .run_state import current_round_dir, current_run_dir, update_result
from .text_utils import iso_now

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def _is_binary(path: Path) -> bool:
    try:
        return b"\x00" in path.read_bytes()[:2048]
    except OSError:
        return False


def import_response_file(root: Path, file_path: Path, max_bytes: int = MAX_RESPONSE_BYTES) -> Path:
    source = file_path.expanduser()
    if not source.is_absolute():
        source = root / source
    if not source.exists() or not source.is_file():
        raise RuntimeError(f"Response file not found: {file_path}")
    size = source.stat().st_size
    if size > max_bytes:
        raise RuntimeError(f"Response file is too large: {size} bytes; limit is {max_bytes} bytes")
    if _is_binary(source):
        raise RuntimeError(f"Response file appears to be binary: {file_path}")
    try:
        raw = source.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise RuntimeError(f"Response file must be valid UTF-8: {exc}") from exc
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    overwritten_raw = (round_path / "03_model_response_raw.md").exists()
    overwritten_patch = (round_path / "04_response_patch.diff").exists()
    extracted, _patch = save_model_response(round_path, raw)
    update_result(
        round_path,
        status="patch_extracted" if extracted else "response_saved",
        patch_saved=True,
        patch_extracted=extracted,
        imported_response_path=str(source),
        imported_at=iso_now(),
        raw_response_overwritten=overwritten_raw,
        patch_file_overwritten=overwritten_patch,
        next_action="run see preview-patch or see apply" if extracted else "paste or import a valid unified diff patch",
    )
    return round_path
