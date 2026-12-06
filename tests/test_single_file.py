import subprocess
import sys
from pathlib import Path

from tools.build_single_file import DEFAULT_OUT, build


def test_single_file_runs(tmp_path):
    out = build(tmp_path / "game.py")
    result = subprocess.run([sys.executable, str(out), "--help"], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "--fast" in result.stdout


def test_single_file_is_up_to_date(tmp_path):
    fresh = build(tmp_path / "game.py").read_text(encoding="utf-8")
    committed = Path(DEFAULT_OUT).read_text(encoding="utf-8")
    assert committed == fresh, "dist/prairie_schooner_game.py is stale: run python tools/build_single_file.py"
