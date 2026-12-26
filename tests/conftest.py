import subprocess
import sys

import pytest

from factory.workspace import Workspace


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / "app.py").write_text("VALUE = 1\n")
    (tmp_path / "check.py").write_text("import app\nassert app.VALUE == 2\n")
    for args in (
        ["init", "-q"],
        ["config", "user.name", "test"],
        ["config", "user.email", "test@example.com"],
        ["add", "-A"],
        ["commit", "-qm", "start"],
    ):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    return Workspace(tmp_path, [sys.executable, "-B", "check.py"])
