from __future__ import annotations

from pathlib import Path

from see.patch_store import save_model_response


def test_save_model_response_writes_extracted_patch_with_lf(tmp_path: Path) -> None:
    raw_response = (
        "Explanation\r\n"
        "```diff\r\n"
        "diff --git a/sample.py b/sample.py\r\n"
        "--- a/sample.py\r\n"
        "+++ b/sample.py\r\n"
        "@@ -1 +1 @@\r\n"
        "-old\r\n"
        "+new\r\n"
        "```\r\n"
    )
    extracted, patch = save_model_response(tmp_path, raw_response)
    patch_bytes = (tmp_path / "04_response_patch.diff").read_bytes()

    assert extracted is True
    assert patch.endswith("\n")
    assert b"\r\n" not in patch_bytes
    assert b"\n" in patch_bytes
