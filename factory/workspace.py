"""The only place where the factory touches files or runs commands."""

import os
import subprocess
from pathlib import Path, PurePosixPath

from .schemas import FileChange

MAX_FILES = 10
MAX_BYTES = 100_000
# The agent cannot rewrite its own rules, the CI that judges it, or its tests.
PROTECTED = (".git", ".github", "factory", "tests")
# Any of these could switch the tests off from anywhere in the project.
PROTECTED_FILES = (
    "conftest.py",
    "pytest.ini",
    "tox.ini",
    "setup.cfg",
    "pyproject.toml",
)
SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")


class UnsafeChange(Exception):
    pass


class Workspace:
    def __init__(self, root: Path, test_command: list[str], timeout: int = 120):
        self.root = root.resolve()
        self.test_command = test_command
        self.timeout = timeout

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=self.root, check=True, capture_output=True, text=True
        ).stdout

    def read_files(self) -> str:
        parts = []
        for name in self.git("ls-files").splitlines():
            path = self.root / name
            if path.is_symlink() or path.stat().st_size > MAX_BYTES:
                continue
            try:
                parts.append(f'<file path="{name}">\n{path.read_text()}\n</file>')
            except UnicodeDecodeError:
                continue
        return "\n".join(parts)

    def check(self, files: list[FileChange]) -> None:
        if not files:
            raise UnsafeChange("the change is empty")
        if len(files) > MAX_FILES:
            raise UnsafeChange(f"the change touches more than {MAX_FILES} files")
        for file in files:
            path = PurePosixPath(file.path)
            if path.is_absolute() or ".." in path.parts or "\\" in file.path:
                raise UnsafeChange(f"{file.path}: outside the project")
            if path.parts and path.parts[0].lower() in PROTECTED:
                raise UnsafeChange(f"{file.path}: protected path")
            if path.name.lower() in PROTECTED_FILES:
                raise UnsafeChange(f"{file.path}: protected file")
            # Resolving also catches symlinks that lead outside or to a protected path.
            target = (self.root / path).resolve()
            if not target.is_relative_to(self.root) or target == self.root:
                raise UnsafeChange(f"{file.path}: outside the project")
            if target.relative_to(self.root).parts[0].lower() in PROTECTED:
                raise UnsafeChange(f"{file.path}: protected path")
            if len(file.content.encode()) > MAX_BYTES:
                raise UnsafeChange(f"{file.path}: too large")

    def apply(self, files: list[FileChange]) -> None:
        self.check(files)  # Everything is checked before anything is written
        for file in files:
            target = self.root / file.path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(file.content)

    def run_tests(self) -> tuple[bool, str]:
        # Generated code runs here, so it must not see credentials.
        env = {
            name: value
            for name, value in os.environ.items()
            if not any(word in name.upper() for word in SECRET_WORDS)
        }
        try:
            result = subprocess.run(
                self.test_command,
                cwd=self.root,
                env=env,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired:
            return False, f"The tests did not finish in {self.timeout} seconds."
        return result.returncode == 0, (result.stdout + result.stderr)[-6_000:]

    def diff(self) -> str:
        self.git("add", "--all")
        return self.git("diff", "--cached")

    def reset(self) -> None:
        self.git("reset", "--quiet", "--hard")
        self.git("clean", "-fdq")
