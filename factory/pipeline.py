"""Triage, implement, test, review. It ends with a pull request or with a person."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from .llm import Model, ModelError
from .schemas import Change, Review, Triage
from .workspace import UnsafeChange, Workspace


class Outcome(StrEnum):
    READY_FOR_REVIEW = "ready_for_review"
    NEEDS_HUMAN = "needs_human"


@dataclass
class Result:
    outcome: Outcome
    reason: str
    summary: str = ""
    diff: str = ""
    criteria: list[str] = field(default_factory=list)
    rounds: int = 0


class Pipeline:
    def __init__(
        self,
        model: Model,
        workspace: Workspace,
        max_rounds: int = 3,
        log: Callable[[str], None] = print,
    ):
        self.model = model
        self.workspace = workspace
        self.max_rounds = max_rounds
        self.log = log

    def run(self, task: str) -> Result:
        try:
            result = self._run(task)
        except ModelError as error:
            result = Result(Outcome.NEEDS_HUMAN, str(error))
        if result.outcome is Outcome.NEEDS_HUMAN:
            self.workspace.reset()  # Never leave half a change behind
        self.log(f"{result.outcome}: {result.reason}")
        return result

    def _run(self, task: str) -> Result:
        files = self.workspace.read_files()
        triage = self.model.ask(
            "triage",
            "Decide whether this task is clear enough to implement without guessing. "
            "If it is, list acceptance criteria that a test could check. If it is not, "
            f"say what is missing.\n<task>{task}</task>\n<files>{files}</files>",
            Triage,
        )
        self.log(f"triage: ready={triage.ready}")
        if not triage.ready:
            return Result(Outcome.NEEDS_HUMAN, triage.reason)

        criteria = "\n".join(f"- {item}" for item in triage.acceptance_criteria)
        feedback = ""
        for round_number in range(1, self.max_rounds + 1):
            change = self.model.ask(
                "implement",
                "Implement the task with the smallest reasonable change. Return the "
                "complete contents of every file you create or modify. You cannot edit "
                "tests, CI or the factory.\n"
                f"<task>{task}</task>\nAcceptance criteria:\n{criteria}\n"
                f"<files>{self.workspace.read_files()}</files>\n{feedback}",
                Change,
            )
            try:
                self.workspace.apply(change.files)
            except UnsafeChange as error:
                self.log(f"round {round_number}: rejected, {error}")
                feedback = f"Your last change was rejected: {error}."
                continue

            passed, output = self.workspace.run_tests()
            self.log(f"round {round_number}: tests {'pass' if passed else 'fail'}")
            if not passed:
                feedback = f"The tests failed.\n<test_output>{output}</test_output>"
                continue

            diff = self.workspace.diff()
            if not diff:
                feedback = "Your last answer did not change anything."
                continue
            # A fresh prompt: the reviewer does not see the author's reasoning.
            review = self.model.ask(
                "review",
                "Review this change against the criteria. Look for wrong behavior, "
                "missing cases and unrelated edits. Request changes only for problems "
                f"that matter.\n<task>{task}</task>\nAcceptance criteria:\n{criteria}\n"
                f"<diff>{diff}</diff>",
                Review,
            )
            self.log(f"round {round_number}: review {review.verdict}")
            if review.verdict == "approve":
                return Result(
                    Outcome.READY_FOR_REVIEW,
                    "tests pass and the automatic review approved",
                    change.summary,
                    diff,
                    triage.acceptance_criteria,
                    round_number,
                )
            feedback = "The reviewer asked for changes:\n" + "\n".join(review.comments)

        return Result(
            Outcome.NEEDS_HUMAN,
            f"no acceptable change after {self.max_rounds} rounds",
            rounds=self.max_rounds,
        )
