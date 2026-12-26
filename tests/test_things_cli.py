#!/usr/bin/env python3

"""Module documentation goes here."""

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

from things_cli import cli, mcp


class ThingsCLICase(unittest.TestCase):
    """Class documentation goes here."""

    things3_cli = cli.ThingsCLI(database="tests/main.sqlite")

    def _test_main(self, args, expected):
        new_out = io.StringIO()
        old_out = sys.stdout
        try:
            sys.stdout = new_out
            self.things3_cli.main(args)
        finally:
            sys.stdout = old_out
        self.assertIn(expected, new_out.getvalue())

    def test_methods(self):
        """Invoke all commands."""
        parser = self.things3_cli.get_parser()
        for command in parser._subparsers._actions[1].choices:  # noqa # pylint: disable=protected-access
            if command not in [
                "feedback",
                "search",
                "logtoday",
                "createdtoday",
                "add",
                "complete",
            ]:
                args = parser.parse_args([command])
                self._test_main(args, " ")
                args = parser.parse_args(["-r", command])
                self._test_main(args, " ")
                args = parser.parse_args(["-r", "-o", command])
                self._test_main(args, " ")
                args = parser.parse_args(["-r", "-c", command])
                self._test_main(args, ";")
                args = parser.parse_args(["-r", "-j", command])
                self._test_main(args, " ")
            elif command in ["logtoday"]:
                args = parser.parse_args([command])
                self._test_main(args, "")
            elif command in ["search"]:
                args = parser.parse_args([command, "To-Do in Inbox"])
                self._test_main(args, "To-Do in Inbox")
        args = parser.parse_args(["search", "To-Do"])
        self._test_main(args, "To-Do in Today")

    def test_noparam(self):
        """Test no parameter."""
        new_out = io.StringIO()
        old_out = sys.stdout
        with self.assertRaises(SystemExit):
            sys.stderr = new_out
            self.things3_cli.main()
        sys.stderr = old_out
        self.assertIn("usage:", new_out.getvalue())
        with self.assertRaises(SystemExit):
            sys.stderr = new_out
            cli.main()
        sys.stderr = old_out
        self.assertIn("usage:", new_out.getvalue())

    def test_today(self):
        """Test Today."""
        args = self.things3_cli.get_parser().parse_args(
            ["-d", "tests/main.sqlite", "today"]
        )
        new_out = io.StringIO()
        old_out = sys.stdout
        try:
            sys.stdout = new_out
            self.things3_cli.main(args)
        finally:
            sys.stdout = old_out
        self.assertIn("To-Do in Today", new_out.getvalue())

    def test_csv(self):
        """Test Next via CSV."""
        args = self.things3_cli.get_parser().parse_args(
            ["-d", "tests/main.sqlite", "-c", "anytime"]
        )
        new_out = io.StringIO()
        old_out = sys.stdout
        try:
            sys.stdout = new_out
            self.things3_cli.main(args)
        finally:
            sys.stdout = old_out
        self.assertIn("E18tg5qepzrQk9J6jQtb5C", new_out.getvalue())

    def test_json(self):
        """Test Upcoming via JSON."""
        args = self.things3_cli.get_parser().parse_args(
            ["-d", "tests/main.sqlite", "-j", "upcoming"]
        )
        new_out = io.StringIO()
        old_out = sys.stdout
        try:
            sys.stdout = new_out
            self.things3_cli.main(args)
        finally:
            sys.stdout = old_out
        self.assertIn("7F4vqUNiTvGKaCUfv5pqYG", new_out.getvalue())

    def _run_cli(self, argv, state):
        """Run the CLI against the fake MCP server and return its result."""
        with tempfile.TemporaryDirectory() as directory:
            state_path = os.path.join(directory, "state.json")
            with open(state_path, "w", encoding="utf-8") as state_file:
                json.dump(state, state_file)
            fake_server = os.path.join(os.path.dirname(__file__), "fake_thingscli.py")
            env = {
                "THINGSCLI": f"{sys.executable} {fake_server}",
                "FAKE_MCP_STATE": state_path,
            }
            stdout, stderr = io.StringIO(), io.StringIO()
            code = 0
            args = self.things3_cli.get_parser().parse_args(argv)
            with mock.patch.dict(os.environ, env):
                try:
                    with (
                        contextlib.redirect_stdout(stdout),
                        contextlib.redirect_stderr(stderr),
                    ):
                        self.things3_cli.main(args)
                except SystemExit as exc:
                    code = exc.code
            with open(state_path, encoding="utf-8") as state_file:
                final_state = json.load(state_file)
        return code, stdout.getvalue(), stderr.getvalue(), final_state

    @staticmethod
    def _state(**kwargs):
        """Return a fake server state with empty collections."""
        state = {
            "areas": [],
            "projects": [],
            "todos": [],
            "calls": [],
            "nextId": 0,
        }
        state.update(kwargs)
        return state

    def test_add_todo_with_area(self):
        """Add a to-do to an area through the fake MCP server."""
        state = self._state(
            areas=[{"id": "area-home", "type": "area", "attributes": {"title": "Home"}}]
        )
        code, stdout, stderr, final = self._run_cli(
            ["add", "Buy batteries", "--area", "Home"], state
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertIn("Created: Buy batteries (new-1)", stdout)
        self.assertEqual(
            final["calls"][0],
            {
                "name": "FindItems",
                "arguments": {"types": ["area"], "title": "Home"},
            },
        )
        create_calls = [
            call for call in final["calls"] if call["name"] == "CreateOrUpdateItems"
        ]
        self.assertEqual(len(create_calls), 1)
        self.assertEqual(
            create_calls[0]["arguments"]["items"][0]["attributes"],
            {"title": "Buy batteries", "list-id": "area-home"},
        )

    def test_add_todo_with_options_json(self):
        """Add a to-do to a project with notes, when, deadline and JSON output."""
        state = self._state(
            projects=[
                {
                    "id": "project-travel",
                    "type": "project",
                    "attributes": {"title": "Travel"},
                }
            ]
        )
        code, stdout, stderr, final = self._run_cli(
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
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        item = json.loads(stdout)
        self.assertEqual(item["id"], "new-1")
        self.assertEqual(
            item["attributes"],
            {
                "title": "Plan trip",
                "list-id": "project-travel",
                "notes": "Bring map",
                "when": "2027-06-30@09:00",
                "deadline": "2027-01-01",
            },
        )
        self.assertEqual(final["todos"][0]["attributes"]["list-id"], "project-travel")

    def test_add_todo_rejects_area_and_project(self):
        """Reject add with both --area and --project."""
        code, _, stderr, final = self._run_cli(
            ["add", "Buy batteries", "--area", "Home", "--project", "Travel"],
            self._state(),
        )
        self.assertEqual(code, 1)
        self.assertIn("Use either --area or --project", stderr)
        self.assertEqual(final["calls"], [])

    def test_add_todo_unknown_area(self):
        """Fail add if the area title does not exist."""
        code, _, stderr, final = self._run_cli(
            ["add", "Buy batteries", "--area", "Missing"],
            self._state(
                areas=[
                    {
                        "id": "area-home",
                        "type": "area",
                        "attributes": {"title": "Home"},
                    }
                ]
            ),
        )
        self.assertEqual(code, 1)
        self.assertIn("Area not found: Missing", stderr)
        self.assertIn("Available areas:", stderr)
        self.assertIn("Home (area-home)", stderr)
        self.assertEqual(final["todos"], [])
        self.assertNotIn("CreateOrUpdateItems", [c["name"] for c in final["calls"]])

    def test_add_todo_unknown_project(self):
        """Fail add if the project title does not exist and list choices."""
        code, _, stderr, final = self._run_cli(
            ["add", "Buy batteries", "--project", "Missing"],
            self._state(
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
        self.assertEqual(code, 1)
        self.assertIn("Project not found: Missing", stderr)
        self.assertIn("Available projects:", stderr)
        self.assertIn("Travel (project-travel)", stderr)
        self.assertIn("Work (project-work)", stderr)
        self.assertLess(
            stderr.index("Travel (project-travel)"),
            stderr.index("Work (project-work)"),
        )
        self.assertEqual(final["todos"], [])

    def test_add_completion_and_parser_wiring(self):
        """Complete area/project titles from the database and wire both options."""
        parser = self.things3_cli.get_parser()
        args = parser.parse_args(["-d", "tests/main.sqlite", "add", "Buy batteries"])
        self.assertEqual(
            cli.complete_area_titles(prefix="Area", parsed_args=args),
            ["Area 1", "Area 2", "Area 3"],
        )
        self.assertEqual(
            cli.complete_project_titles(prefix="Project", parsed_args=args),
            ["Project in Area 1", "Project without Area"],
        )
        self.assertEqual(
            cli.complete_area_titles(prefix="Missing", parsed_args=args), []
        )
        self.assertEqual(
            cli.complete_area_titles(
                prefix="", parsed_args=argparse.Namespace(database="/nonexistent")
            ),
            [],
        )
        subparsers = next(
            action
            for action in parser._actions  # pylint: disable=protected-access
            if getattr(action, "choices", None) and "add" in action.choices
        )
        add_parser = subparsers.choices["add"]
        actions = {action.dest: action for action in add_parser._actions}
        self.assertIs(actions["area"].completer, cli.complete_area_titles)
        self.assertIs(actions["project"].completer, cli.complete_project_titles)

    def test_add_todo_multiple_areas(self):
        """Fail add if several areas have the requested title."""
        state = self._state(
            areas=[
                {"id": "area-1", "type": "area", "attributes": {"title": "Home"}},
                {"id": "area-2", "type": "area", "attributes": {"title": "Home"}},
            ]
        )
        code, _, stderr, final = self._run_cli(
            ["add", "Buy batteries", "--area", "Home"], state
        )
        self.assertEqual(code, 1)
        self.assertIn("Multiple areas match", stderr)
        self.assertIn("area-1", stderr)
        self.assertIn("area-2", stderr)
        self.assertEqual(final["todos"], [])

    def test_complete_todo(self):
        """Complete the single matching to-do."""
        state = self._state(
            todos=[
                {
                    "id": "todo-1",
                    "type": "to-do",
                    "attributes": {"title": "Buy batteries"},
                }
            ]
        )
        code, stdout, stderr, final = self._run_cli(
            ["complete", "Buy batteries"], state
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertIn("Completed: Buy batteries (todo-1)", stdout)
        self.assertTrue(final["todos"][0]["attributes"]["completed"])
        update_calls = [
            call for call in final["calls"] if call["name"] == "CreateOrUpdateItems"
        ]
        self.assertEqual(
            update_calls[0]["arguments"],
            {
                "items": [
                    {
                        "type": "to-do",
                        "id": "todo-1",
                        "operation": "update",
                        "attributes": {"completed": True},
                    }
                ]
            },
        )

    def test_complete_todo_ambiguous(self):
        """Change nothing if several to-dos match."""
        state = self._state(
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
        code, _, stderr, final = self._run_cli(["complete", "Buy"], state)
        self.assertEqual(code, 1)
        self.assertIn("Multiple to-dos match", stderr)
        self.assertIn("todo-1", stderr)
        self.assertIn("todo-2", stderr)
        self.assertNotIn("completed", final["todos"][0]["attributes"])
        self.assertNotIn("CreateOrUpdateItems", [c["name"] for c in final["calls"]])

    def test_complete_todo_not_found(self):
        """Fail complete if no to-do matches."""
        code, _, stderr, _ = self._run_cli(["complete", "Buy batteries"], self._state())
        self.assertEqual(code, 1)
        self.assertIn("No open to-do matches: Buy batteries", stderr)

    def test_mcp_tool_error(self):
        """Print MCP tool errors and exit non-zero."""
        state = self._state(fail="CreateOrUpdateItems", failText="Invalid deadline")
        code, _, stderr, final = self._run_cli(["add", "Buy batteries"], state)
        self.assertEqual(code, 1)
        self.assertIn("things-cli: Invalid deadline", stderr)
        self.assertEqual(final["todos"], [])

    def test_find_items_pagination(self):
        """Follow the nextCursor returned by FindItems."""

        class FakeClient:
            """Return two pages of results."""

            def __init__(self):
                self.calls = []

            def call(self, name, arguments):
                """Record the call and return the next page."""
                self.calls.append((name, arguments))
                if len(self.calls) == 1:
                    return {"items": [{"id": "a"}], "nextCursor": "cursor-1"}
                return {"items": [{"id": "b"}]}

        client = FakeClient()
        items = mcp.find_items(client, types=["to-do"])
        self.assertEqual([item["id"] for item in items], ["a", "b"])
        self.assertEqual(client.calls[0], ("FindItems", {"types": ["to-do"]}))
        self.assertEqual(client.calls[1], ("FindItems", {"cursor": "cursor-1"}))

    def test_missing_thingscli(self):
        """Report a clear error if thingscli cannot be started."""
        args = self.things3_cli.get_parser().parse_args(["add", "Buy batteries"])
        stderr = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"THINGSCLI": "/nonexistent/thingscli"}),
            self.assertRaises(SystemExit) as context,
            contextlib.redirect_stderr(stderr),
        ):
            self.things3_cli.main(args)
        self.assertEqual(context.exception.code, 1)
        self.assertIn("Could not start thingscli mcp", stderr.getvalue())

    def test_thingscli_discovery(self):
        """Find thingscli in the app bundle, PATH, or fail clearly."""
        with mock.patch.dict(os.environ, {"THINGSCLI": ""}):
            with mock.patch("things_cli.mcp.os.path.exists", return_value=True):
                self.assertEqual(mcp.find_thingscli(), [mcp.DEFAULT_THINGSCLI])
            with (
                mock.patch("things_cli.mcp.os.path.exists", return_value=False),
                mock.patch(
                    "things_cli.mcp.shutil.which", return_value="/opt/thingscli"
                ),
            ):
                self.assertEqual(mcp.find_thingscli(), ["/opt/thingscli"])
            with (
                mock.patch("things_cli.mcp.os.path.exists", return_value=False),
                mock.patch("things_cli.mcp.shutil.which", return_value=None),
                self.assertRaises(mcp.MCPError),
            ):
                mcp.find_thingscli()

    def test_mcp_client_close_without_start(self):
        """Closing an unstarted MCP client is a no-op."""
        mcp.MCPClient(command=["thingscli"]).close()


if __name__ == "__main__":
    unittest.main()
