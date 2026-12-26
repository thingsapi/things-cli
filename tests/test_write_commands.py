"""Tests for MCP-backed write commands."""

import json

import pytest

from things_cli import cli


def test_add_todo_with_area(run_cli, make_state):
    """Add a to-do to an area through the fake MCP server."""
    state = make_state(
        areas=[{"id": "area-home", "type": "area", "attributes": {"title": "Home"}}]
    )
    code, stdout, stderr, final = run_cli(
        ["add", "Buy batteries", "--area", "Home"], state
    )
    assert code == 0
    assert stderr == ""
    assert "Created: Buy batteries (new-1)" in stdout
    assert final["calls"][0] == {
        "name": "FindItems",
        "arguments": {"types": ["area"], "title": "Home"},
    }
    create_calls = [
        call for call in final["calls"] if call["name"] == "CreateOrUpdateItems"
    ]
    assert len(create_calls) == 1
    assert create_calls[0]["arguments"]["items"][0]["attributes"] == {
        "title": "Buy batteries",
        "list-id": "area-home",
    }


def test_add_todo_with_options_json(run_cli, make_state):
    """Add a to-do with notes, when, deadline, and JSON output."""
    state = make_state(
        projects=[
            {
                "id": "project-travel",
                "type": "project",
                "attributes": {"title": "Travel"},
            }
        ]
    )
    code, stdout, stderr, final = run_cli(
        [
            "-j",
            "add",
            "Plan trip",
            "--project",
            "Travel",
            "--notes",
            "Bring map",
            "--when",
            "2027-06-30@09:00",
            "--deadline",
            "2027-01-01",
        ],
        state,
    )
    assert code == 0
    assert stderr == ""
    item = json.loads(stdout)
    assert item["id"] == "new-1"
    assert item["attributes"] == {
        "title": "Plan trip",
        "list-id": "project-travel",
        "notes": "Bring map",
        "when": "2027-06-30@09:00",
        "deadline": "2027-01-01",
    }
    assert final["todos"][0]["attributes"]["list-id"] == "project-travel"


def test_add_todo_rejects_area_and_project(run_cli, make_state):
    """Reject add with both --area and --project."""
    code, _, stderr, final = run_cli(
        ["add", "Buy batteries", "--area", "Home", "--project", "Travel"],
        make_state(),
    )
    assert code == 1
    assert "Use either --area or --project" in stderr
    assert final["calls"] == []


def test_add_todo_unknown_area(run_cli, make_state):
    """Fail add if the area title does not exist."""
    code, _, stderr, final = run_cli(
        ["add", "Buy batteries", "--area", "Missing"],
        make_state(
            areas=[
                {
                    "id": "area-home",
                    "type": "area",
                    "attributes": {"title": "Home"},
                }
            ]
        ),
    )
    assert code == 1
    assert "Area not found: Missing" in stderr
    assert "Available areas:" in stderr
    assert "Home (area-home)" in stderr
    assert final["todos"] == []
    assert "CreateOrUpdateItems" not in [call["name"] for call in final["calls"]]


def test_add_todo_unknown_project(run_cli, make_state):
    """Fail add if the project title does not exist and list choices."""
    code, _, stderr, final = run_cli(
        ["add", "Buy batteries", "--project", "Missing"],
        make_state(
            projects=[
                {
                    "id": "project-travel",
                    "type": "project",
                    "attributes": {"title": "Travel"},
                },
                {
                    "id": "project-work",
                    "type": "project",
                    "attributes": {"title": "Work"},
                },
            ]
        ),
    )
    assert code == 1
    assert "Project not found: Missing" in stderr
    assert "Available projects:" in stderr
    assert "Travel (project-travel)" in stderr
    assert "Work (project-work)" in stderr
    assert stderr.index("Travel (project-travel)") < stderr.index("Work (project-work)")
    assert final["todos"] == []


def test_add_todo_multiple_areas(run_cli, make_state):
    """Fail add if several areas have the requested title."""
    state = make_state(
        areas=[
            {"id": "area-1", "type": "area", "attributes": {"title": "Home"}},
            {"id": "area-2", "type": "area", "attributes": {"title": "Home"}},
        ]
    )
    code, _, stderr, final = run_cli(["add", "Buy batteries", "--area", "Home"], state)
    assert code == 1
    assert "Multiple areas match" in stderr
    assert "area-1" in stderr
    assert "area-2" in stderr
    assert final["todos"] == []


def test_add_todo_dry_run(run_cli, make_state):
    """Do not modify Things during an add dry run."""
    code, stdout, stderr, final = run_cli(
        ["add", "Buy batteries", "--dry-run"], make_state()
    )
    assert code == 0
    assert stderr == ""
    assert "Would create: Buy batteries" in stdout
    assert final["todos"] == []
    create_call = next(
        call for call in final["calls"] if call["name"] == "CreateOrUpdateItems"
    )
    assert create_call["arguments"]["dryRun"] is True


def test_complete_todo(run_cli, make_state):
    """Complete the single matching to-do."""
    state = make_state(
        todos=[
            {
                "id": "todo-1",
                "type": "to-do",
                "attributes": {"title": "Buy batteries"},
            }
        ]
    )
    code, stdout, stderr, final = run_cli(["complete", "Buy batteries"], state)
    assert code == 0
    assert stderr == ""
    assert "Completed: Buy batteries (todo-1)" in stdout
    assert final["todos"][0]["attributes"]["completed"] is True
    update_call = next(
        call for call in final["calls"] if call["name"] == "CreateOrUpdateItems"
    )
    assert update_call["arguments"] == {
        "items": [
            {
                "type": "to-do",
                "id": "todo-1",
                "operation": "update",
                "attributes": {"completed": True},
            }
        ]
    }


def test_complete_todo_by_id(run_cli, make_state):
    """Complete a to-do directly by UUID."""
    state = make_state(
        todos=[
            {
                "id": "todo-1",
                "type": "to-do",
                "attributes": {"title": "Buy batteries"},
            }
        ]
    )
    code, stdout, stderr, final = run_cli(["complete", "--id", "todo-1"], state)
    assert code == 0
    assert stderr == ""
    assert "Completed: Buy batteries (todo-1)" in stdout
    assert final["todos"][0]["attributes"]["completed"] is True
    assert final["calls"][0]["name"] == "CreateOrUpdateItems"


def test_complete_todo_dry_run(run_cli, make_state):
    """Do not modify Things during a complete dry run."""
    state = make_state(
        todos=[
            {
                "id": "todo-1",
                "type": "to-do",
                "attributes": {"title": "Buy batteries"},
            }
        ]
    )
    code, stdout, stderr, final = run_cli(
        ["complete", "Buy batteries", "--dry-run"], state
    )
    assert code == 0
    assert stderr == ""
    assert "Would complete: Buy batteries" in stdout
    assert "completed" not in final["todos"][0]["attributes"]
    update_call = next(
        call for call in final["calls"] if call["name"] == "CreateOrUpdateItems"
    )
    assert update_call["arguments"]["dryRun"] is True


def test_complete_todo_ambiguous(run_cli, make_state):
    """Change nothing if several to-dos match."""
    state = make_state(
        todos=[
            {
                "id": "todo-1",
                "type": "to-do",
                "attributes": {"title": "Buy batteries"},
            },
            {
                "id": "todo-2",
                "type": "to-do",
                "attributes": {"title": "Buy batteries for remote"},
            },
        ]
    )
    code, _, stderr, final = run_cli(["complete", "Buy"], state)
    assert code == 1
    assert "Multiple to-dos match" in stderr
    assert "todo-1" in stderr
    assert "todo-2" in stderr
    assert "completed" not in final["todos"][0]["attributes"]
    assert "CreateOrUpdateItems" not in [call["name"] for call in final["calls"]]


def test_complete_todo_not_found(run_cli, make_state):
    """Fail complete if no to-do matches."""
    code, _, stderr, _ = run_cli(["complete", "Buy batteries"], make_state())
    assert code == 1
    assert "No open to-do matches: Buy batteries" in stderr


def test_complete_requires_title_or_id(run_cli, make_state):
    """Require exactly one of title or --id for complete."""
    code, _, stderr, _ = run_cli(["complete"], make_state())
    assert code == 2
    assert "provide either a title or --id" in stderr
    code, _, stderr, _ = run_cli(
        ["complete", "Buy batteries", "--id", "todo-1"], make_state()
    )
    assert code == 2
    assert "provide either a title or --id" in stderr


def test_mcp_tool_error(run_cli, make_state):
    """Print MCP tool errors and exit non-zero."""
    state = make_state(fail="CreateOrUpdateItems", failText="Invalid deadline")
    code, _, stderr, final = run_cli(["add", "Buy batteries"], state)
    assert code == 1
    assert "things-cli: Invalid deadline" in stderr
    assert final["todos"] == []


def test_missing_thingscli(monkeypatch, capsys):
    """Report a clear error if thingscli cannot be started."""
    monkeypatch.setenv("THINGSCLI", "/nonexistent/thingscli")
    args = cli.ThingsCLI().get_parser().parse_args(["add", "Buy batteries"])
    with pytest.raises(SystemExit) as context:
        cli.ThingsCLI().main(args)
    assert context.value.code == 1
    assert "Could not start thingscli mcp" in capsys.readouterr().err
