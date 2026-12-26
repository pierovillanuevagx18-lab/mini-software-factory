# Mini Software Factory

[![CI](https://github.com/pierovillanuevagx18-lab/mini-software-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/pierovillanuevagx18-lab/mini-software-factory/actions/workflows/ci.yml)

An AI agent that takes a task, edits the code, runs the tests, reviews its own change and opens a draft pull request. When it is unsure or keeps failing, it stops and hands the task to a person. **It never merges.**

**Stack:** Python, Claude API with structured outputs, Pydantic, pytest, GitHub CLI.

```mermaid
flowchart LR
    T[Task] --> A{Is it clear?}
    A -- no --> H[A person]
    A -- yes --> B[Edit the code]
    B --> C{Do tests pass?}
    C -- no --> B
    C -- yes --> D{Is the review OK?}
    D -- no --> B
    D -- yes --> P[Draft pull request]
    P --> H
    B -- 3 rounds --> H
```

## Try it without an API key

```bash
python -m venv .venv && source .venv/bin/activate
pip install ".[dev]"
./examples/demo.sh
```

The demo replays prepared model answers over a real project with real tests. The first attempt has a rounding bug, so you can watch the loop recover:

```text
triage: ready=True
round 1: tests fail
round 2: tests pass
round 2: review approve
ready_for_review: tests pass and the automatic review approved
```

## Use it on your own repository

```bash
export ANTHROPIC_API_KEY=...
python -m factory.cli --repo ../my-project --task "Add a CSV export to the sales report"
```

It prints the diff and leaves the change staged. Add `--open-pr` to push a branch and open a draft pull request with [`gh`](https://cli.github.com). Set `FACTORY_MODEL` to use another Claude model.

## Guardrails

| Risk | Defense |
|---|---|
| The agent edits the tests until they pass | `tests/`, CI and test configuration are read-only for it |
| It writes outside the project | Paths are resolved and checked, symlinks included, before anything is written |
| Generated code reads your API key from the environment | Tests run without variables that look like credentials |
| It loops forever | Limits on rounds, test time, number of files and file size |
| It leaves half a change behind | Every failed run restores the repository |
| It approves its own mistakes | The reviewer gets a fresh prompt with only the diff, and a person decides the merge |
| It invents what an unclear task meant | A first step can refuse and ask |

## Limits

- **This is not a sandbox.** Generated code runs with your user's permissions. It can still read files and use the network, so run it in a disposable container for code you do not trust.
- **It reads the whole repository into the prompt.** That works for small projects. A large one needs a search step first.
- **The automated tests use scripted answers.** They check the pipeline and its guardrails, not how good a model is at coding.

## AI-assisted development

I built this project with Claude as a coding agent. The code, tests and documentation were generated with it, and the automated tests above check the behavior.

## Resumen en español

Un agente recibe una tarea, modifica el código, corre las pruebas, revisa el cambio y abre un pull request en borrador. Si la tarea no está clara o falla tres veces, la deriva a una persona. Nunca fusiona por su cuenta.
