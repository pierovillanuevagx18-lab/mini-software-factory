from factory.llm import ScriptedModel
from factory.pipeline import Outcome, Pipeline

READY = {"ready": True, "reason": "clear", "acceptance_criteria": ["VALUE is 2"]}
APPROVE = {"verdict": "approve", "comments": []}


def change(value, path="app.py"):
    return {
        "summary": f"Set {value}",
        "files": [{"path": path, "content": f"VALUE = {value}\n"}],
    }


def run(workspace, **answers):
    model = ScriptedModel(answers)
    result = Pipeline(model, workspace, log=lambda _: None).run("Set VALUE to 2")
    return result, model


def test_good_change_is_offered_for_review(workspace):
    result, _ = run(workspace, triage=[READY], implement=[change(2)], review=[APPROVE])
    assert result.outcome is Outcome.READY_FOR_REVIEW
    assert "+VALUE = 2" in result.diff


def test_failing_tests_go_back_to_the_model(workspace):
    result, model = run(
        workspace, triage=[READY], implement=[change(3), change(2)], review=[APPROVE]
    )
    assert result.rounds == 2
    assert "AssertionError" in model.prompts[2][1]


def test_review_comments_go_back_to_the_model(workspace):
    result, model = run(
        workspace,
        triage=[READY],
        implement=[change(2), change("2  # why")],
        review=[
            {"verdict": "request_changes", "comments": ["Explain the value"]},
            APPROVE,
        ],
    )
    assert result.rounds == 2
    assert "Explain the value" in model.prompts[3][1]


def test_unclear_task_goes_to_a_person_without_writing_code(workspace):
    unclear = {"ready": False, "reason": "Which value?", "acceptance_criteria": []}
    result, model = run(workspace, triage=[unclear])
    assert result.outcome is Outcome.NEEDS_HUMAN
    assert result.reason == "Which value?"
    assert [step for step, _ in model.prompts] == ["triage"]


def test_giving_up_restores_the_project(workspace):
    result, _ = run(workspace, triage=[READY], implement=[change(n) for n in (3, 4, 5)])
    assert result.outcome is Outcome.NEEDS_HUMAN
    assert (workspace.root / "app.py").read_text() == "VALUE = 1\n"
    assert workspace.git("status", "--porcelain") == ""


def test_broken_model_answer_goes_to_a_person(workspace):
    result, _ = run(workspace, triage=[READY], implement=[])
    assert result.outcome is Outcome.NEEDS_HUMAN


def test_the_agent_cannot_pass_by_editing_the_tests(workspace):
    result, _ = run(
        workspace,
        triage=[READY],
        implement=[change(1, "tests/test_app.py"), change(2)],
        review=[APPROVE],
    )
    assert result.rounds == 2
    assert not (workspace.root / "tests").exists()
