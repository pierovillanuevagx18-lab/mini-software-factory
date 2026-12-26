"""python -m factory.cli --repo PATH --task "..." [--open-pr]"""

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from .llm import ClaudeModel, ScriptedModel
from .pipeline import Outcome, Pipeline, Result
from .workspace import Workspace


def pull_request_body(task: str, result: Result) -> str:
    criteria = "\n".join(f"- [ ] {item}" for item in result.criteria)
    quoted = "\n".join(f"> {line}" for line in task.splitlines())
    return (
        f"{result.summary}\n\n## Task\n\n{quoted}\n\n## Check before merging\n\n"
        f"{criteria}\n\nWritten by an AI agent in {result.rounds} round(s). "
        "Tests pass. A person must review and merge it.\n"
    )


def open_pull_request(
    workspace: Workspace, task: str, result: Result, base: str
) -> str:
    title = task.strip().splitlines()[0][:70]
    branch = "factory/" + workspace.git("rev-parse", "--short", "HEAD").strip()
    branch += "-" + "".join(c if c.isalnum() else "-" for c in title.lower())[:40]
    workspace.git("checkout", "-b", branch)
    workspace.git("commit", "-m", title)
    workspace.git("push", "origin", branch)
    with tempfile.NamedTemporaryFile("w", suffix=".md") as body:
        body.write(pull_request_body(task, result))
        body.flush()
        # Always a draft, and there is no merge command anywhere in this project.
        command = ["gh", "pr", "create", "--draft", "--base", base, "--head", branch]
        command += ["--title", title, "--body-file", body.name]
        return subprocess.run(
            command, cwd=workspace.root, check=True, capture_output=True, text=True
        ).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument("--task")
    task.add_argument("--task-file", type=Path)
    parser.add_argument("--tests", default=f"{sys.executable} -m pytest -q")
    parser.add_argument("--script", type=Path, help="replay answers from a JSON file")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--open-pr", action="store_true")
    parser.add_argument("--base", default="main")
    args = parser.parse_args()

    workspace = Workspace(args.repo, shlex.split(args.tests))
    if workspace.git("status", "--porcelain"):
        parser.error("the repository has uncommitted changes")
    text = args.task or args.task_file.read_text()
    model = (
        ScriptedModel(json.loads(args.script.read_text()))
        if args.script
        else ClaudeModel()
    )
    result = Pipeline(model, workspace, args.rounds).run(text)
    if result.outcome is Outcome.NEEDS_HUMAN:
        return 2
    if args.open_pr:
        print(open_pull_request(workspace, text, result, args.base))
    else:
        print(result.diff)
    return 0


if __name__ == "__main__":
    sys.exit(main())
