"""Tests for read commands, filters, and completions."""

import argparse

import pytest
import things as api

from things_cli import cli, targets


def command_choices(parser):
    """Return the subcommand choices of the CLI parser."""
    subparsers = next(
        action
        for action in parser._actions
        if getattr(action, "choices", None) and "today" in action.choices
    )
    return subparsers.choices


def test_methods(run_cli, things_db):
    """Invoke all read commands with all output formats."""
    parser = cli.ThingsCLI(database=things_db).get_parser()
    for command in command_choices(parser):
        if command not in [
            "feedback",
            "search",
            "logtoday",
            "logyesterday",
            "createdtoday",
            "add",
            "complete",
        ]:
            for argv, expected in [
                ([command], " "),
                (["-r", command], " "),
                (["-r", "-o", command], " "),
                (["-r", "-c", command], ";"),
                (["-r", "-j", command], " "),
            ]:
                code, stdout, stderr, _ = run_cli(argv)
                assert code == 0
                assert stderr == ""
                assert expected in stdout
        elif command in ["logtoday", "logyesterday"]:
            code, _, stderr, _ = run_cli([command])
            assert code == 0
            assert stderr == ""
        elif command == "search":
            code, stdout, _, _ = run_cli([command, "To-Do in Inbox"])
            assert code == 0
            assert "To-Do in Inbox" in stdout
    code, stdout, _, _ = run_cli(["search", "To-Do"])
    assert code == 0
    assert "To-Do in Today" in stdout


def test_noparam(capsys):
    """Print usage when no command is provided."""
    with pytest.raises(SystemExit):
        cli.ThingsCLI().main()
    assert "usage:" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main()
    assert "usage:" in capsys.readouterr().err


def test_today(run_cli, things_db):
    """Show tasks scheduled for today including their notes."""
    code, stdout, _, _ = run_cli(["-d", things_db, "today"])
    assert code == 0
    assert "To-Do in Today" in stdout
    assert "  With\n  Notes\n" in stdout


def test_anytime_hides_projects(run_cli):
    """Anytime shows to-dos only, not projects or headings."""
    code, stdout, _, _ = run_cli(["anytime"])
    assert code == 0
    assert "To-Do in Anytime" in stdout
    assert "\n- Project in Area 1 (" not in stdout
    assert "\n- Project without Area (" not in stdout


def test_logbook_date(run_cli):
    """Filter logbook entries by completion date."""
    code, stdout, _, _ = run_cli(["logbook", "--date", "2021-03-28"])
    assert code == 0
    assert "Completed To-Do in Project" in stdout
    code, _, _, _ = run_cli(["logyesterday"])
    assert code == 0


def test_gantt_output(run_cli):
    """Render the gantt chart as a styled mermaid document."""
    code, stdout, stderr, _ = run_cli(["-g", "-r", "all"])
    assert code == 0
    assert stderr == ""
    assert stdout.startswith("%%{init:")
    assert "\ngantt\n" in stdout
    assert "todayMarker off" in stdout
    assert "axisFormat  %b %d" in stdout
    assert "section " in stdout


def test_csv(run_cli, things_db):
    """Render tasks as CSV."""
    code, stdout, _, _ = run_cli(["-d", things_db, "-c", "anytime"])
    assert code == 0
    assert "E18tg5qepzrQk9J6jQtb5C" in stdout


def test_json(run_cli, things_db):
    """Render upcoming tasks as JSON."""
    code, stdout, _, _ = run_cli(["-d", things_db, "-j", "upcoming"])
    assert code == 0
    assert "7F4vqUNiTvGKaCUfv5pqYG" in stdout


def test_filter_by_area_title_and_uuid(run_cli, things_db):
    """Accept either an area title or its UUID for filtering."""
    area = next(
        item for item in api.areas(filepath=things_db) if item["title"] == "Area 1"
    )
    by_title = run_cli(["-a", "Area 1", "todos"])
    by_uuid = run_cli(["-a", area["uuid"], "todos"])
    assert by_title[0] == 0
    assert by_uuid[0] == 0
    assert by_title[1] == by_uuid[1]
    assert "To-Do in Area 1" in by_title[1]


def test_filter_aliases_parse():
    """Support both short and long aliases for global filters."""
    parser = cli.ThingsCLI.get_parser()
    args = parser.parse_args(
        [
            "--area",
            "Home",
            "--project",
            "Travel",
            "--tag",
            "Important",
            "today",
        ]
    )
    assert args.filter_area == "Home"
    assert args.filter_project == "Travel"
    assert args.filter_tag == "Important"


def test_unknown_area_filter(run_cli):
    """Fail clearly when an area filter does not exist."""
    code, _, stderr, _ = run_cli(["-a", "Missing", "todos"])
    assert code == 1
    assert "Area not found: Missing" in stderr
    assert "Available areas:" in stderr
    assert "Area 1" in stderr


def test_add_completion_and_parser_wiring(things_db):
    """Complete titles from the database and wire all filter options."""
    parser = cli.ThingsCLI(database=things_db).get_parser()
    args = parser.parse_args(["-d", things_db, "add", "Buy batteries"])
    assert targets.complete_area_titles(prefix="Area", parsed_args=args) == [
        "Area 1",
        "Area 2",
        "Area 3",
    ]
    assert targets.complete_project_titles(prefix="Project", parsed_args=args) == [
        "Project in Area 1",
        "Project without Area",
    ]
    expected_tags = sorted(
        {tag["title"] for tag in api.tags(filepath=things_db) if tag.get("title")}
    )
    assert targets.complete_tag_titles(prefix="", parsed_args=args) == expected_tags
    assert targets.complete_area_titles(prefix="Missing", parsed_args=args) == []
    assert (
        targets.complete_area_titles(
            prefix="", parsed_args=argparse.Namespace(database="/nonexistent")
        )
        == []
    )

    add_actions = {
        action.dest: action for action in command_choices(parser)["add"]._actions
    }
    assert add_actions["area"].completer is targets.complete_area_titles
    assert add_actions["project"].completer is targets.complete_project_titles
    global_actions = {action.dest: action for action in parser._actions}
    assert global_actions["filter_area"].completer is targets.complete_area_titles
    assert global_actions["filter_project"].completer is targets.complete_project_titles
    assert global_actions["filter_tag"].completer is targets.complete_tag_titles
