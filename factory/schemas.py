"""What the model is allowed to answer at each step."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Triage(Strict):
    """Can this task be done without asking anyone?"""

    ready: bool
    reason: str
    acceptance_criteria: list[str]


class FileChange(Strict):
    path: str
    content: str


class Change(Strict):
    """Complete new contents for each file, not a diff."""

    summary: str
    files: list[FileChange]


class Review(Strict):
    verdict: Literal["approve", "request_changes"]
    comments: list[str]
