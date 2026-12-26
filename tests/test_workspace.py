import sys

import pytest

from factory.schemas import FileChange
from factory.workspace import MAX_BYTES, UnsafeChange


@pytest.mark.parametrize(
    "path",
    [
        "../outside.py",
        "/etc/passwd",
        "a/../../outside.py",
        ".github/workflows/ci.yml",
        ".git/hooks/pre-commit",
        ".GIT/config",
        "tests/test_app.py",
        "./tests/test_app.py",
        "conftest.py",
        "src/conftest.py",
        "pytest.ini",
        "..\\outside.py",
        ".",
    ],
)
def test_unsafe_paths_are_rejected(workspace, path):
    with pytest.raises(UnsafeChange):
        workspace.apply([FileChange(path=path, content="x")])


def test_symlinks_cannot_lead_outside(workspace, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (workspace.root / "link").symlink_to(outside)
    with pytest.raises(UnsafeChange):
        workspace.apply([FileChange(path="link/file.py", content="x")])


def test_one_unsafe_file_blocks_the_whole_change(workspace):
    files = [
        FileChange(path="new.py", content="x"),
        FileChange(path="../bad.py", content="x"),
    ]
    with pytest.raises(UnsafeChange):
        workspace.apply(files)
    assert not (workspace.root / "new.py").exists()


def test_huge_files_are_rejected(workspace):
    with pytest.raises(UnsafeChange):
        workspace.apply([FileChange(path="big.py", content="x" * (MAX_BYTES + 1))])


def test_generated_code_cannot_read_credentials(workspace, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sensitive")
    monkeypatch.setenv("GH_TOKEN", "sensitive")
    code = "import os; print([v for v in os.environ.values() if v == 'sensitive'])"
    workspace.test_command = [sys.executable, "-c", code]
    passed, output = workspace.run_tests()
    assert passed
    assert output.strip() == "[]"


def test_endless_tests_are_stopped(workspace):
    workspace.timeout = 1
    workspace.test_command = [sys.executable, "-c", "while True: pass"]
    passed, output = workspace.run_tests()
    assert not passed
    assert "did not finish" in output
