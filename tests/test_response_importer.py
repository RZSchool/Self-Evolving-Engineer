from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import init_and_start, run_cli
from see.response_importer import import_response_file


PATCH_RESPONSE = """Model response:

```diff
diff --git a/sample.py b/sample.py
--- a/sample.py
+++ b/sample.py
@@ -1 +1 @@
-old
+new
```
"""


def test_import_response_from_file_extracts_patch(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    response_file = tmp_path / "model_response.md"
    response_file.write_text(PATCH_RESPONSE, encoding="utf-8")
    result = run_cli(tmp_path, "import-response", "model_response.md")
    assert result.returncode == 0, result.stdout
    round_path = run_path / "round_001"
    assert (round_path / "03_model_response_raw.md").read_text(encoding="utf-8") == PATCH_RESPONSE
    assert (round_path / "04_response_patch.diff").read_text(encoding="utf-8").startswith("diff --git")
    result_json = json.loads((round_path / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["patch_saved"] is True
    assert result_json["patch_extracted"] is True
    assert result_json["status"] == "patch_extracted"
    assert result_json["next_action"] == "run see preview-patch or see apply"


def test_import_response_without_diff_marks_not_extracted(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    response_file = tmp_path / "model_response.md"
    response_file.write_text("No patch in this response.\n", encoding="utf-8")
    result = run_cli(tmp_path, "import-response", "model_response.md")
    assert result.returncode == 0, result.stdout
    result_json = json.loads((run_path / "round_001" / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["patch_saved"] is True
    assert result_json["patch_extracted"] is False
    assert result_json["status"] == "response_saved"
    assert result_json["next_action"] == "paste or import a valid unified diff patch"


def test_import_response_rejects_large_file(tmp_path: Path) -> None:
    init_and_start(tmp_path)
    response_file = tmp_path / "large_response.md"
    response_file.write_text("x" * 20, encoding="utf-8")
    with pytest.raises(RuntimeError, match="too large"):
        import_response_file(tmp_path, response_file, max_bytes=10)


def test_import_response_rejects_binary_file(tmp_path: Path) -> None:
    init_and_start(tmp_path)
    response_file = tmp_path / "binary_response.md"
    response_file.write_bytes(b"abc\x00def")
    with pytest.raises(RuntimeError, match="binary"):
        import_response_file(tmp_path, response_file)
