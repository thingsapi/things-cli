"""Shared pytest fixtures for the CLI tests."""

from datetime import date, timedelta
import itertools
import json
from pathlib import Path
import shutil
import sqlite3
import sys

import pytest
from things.database import isodate_to_yyyyyyyyyyymmmmddddd

from things_cli import cli


REPO_ROOT = Path(__file__).resolve().parent.parent
FAKE_MCP_SERVER = Path(__file__).resolve().parent / "fake_thingscli.py"


@pytest.fixture(scope="session")
def things_db(tmp_path_factory):
    """Create a copy of the test database with a future upcoming task."""
    path = tmp_path_factory.mktemp("things") / "main.sqlite"
    shutil.copy(REPO_ROOT / "tests" / "main.sqlite", path)
    connection = sqlite3.connect(path)
    future = (date.today() + timedelta(days=30)).isoformat()
    connection.execute(
        "UPDATE TMTask SET startDate = ? WHERE uuid = ?",
        (isodate_to_yyyyyyyyyyymmmmddddd(future), "7F4vqUNiTvGKaCUfv5pqYG"),
    )
    connection.commit()
    connection.close()
    return str(path)


@pytest.fixture
def travel_project():
    """Return a fake project item for the MCP server state."""
    return {
        "id": "project-travel",
        "type": "project",
        "attributes": {"title": "Travel"},
    }


@pytest.fixture
def open_todo():
    """Return a fake open to-do for the MCP server state."""
    return {"id": "todo-1", "type": "to-do", "attributes": {"title": "Buy batteries"}}


@pytest.fixture
def make_state():
    """Return a helper that builds a fake MCP server state."""

    def _make(**kwargs):
        state = {"areas": [], "projects": [], "todos": [], "calls": [], "nextId": 0}
        state.update(kwargs)
        return state

    return _make


@pytest.fixture
def run_cli(things_db, tmp_path, monkeypatch, capsys):
    """Run the CLI against the fake MCP server and return its result."""
    counter = itertools.count()

    def _run(argv, state=None):
        state = (
            state
            if state is not None
            else {"areas": [], "projects": [], "todos": [], "calls": [], "nextId": 0}
        )
        state_path = tmp_path / f"state-{next(counter)}.json"
        state_path.write_text(json.dumps(state), encoding="utf-8")
        monkeypatch.setenv("THINGSCLI", f"{sys.executable} {FAKE_MCP_SERVER}")
        monkeypatch.setenv("FAKE_MCP_STATE", str(state_path))
        instance = cli.ThingsCLI(database=things_db)
        args = instance.get_parser().parse_args(argv)
        code = 0
        try:
            instance.main(args)
        except SystemExit as exc:
            code = exc.code
        captured = capsys.readouterr()
        final_state = json.loads(state_path.read_text(encoding="utf-8"))
        return code, captured.out, captured.err, final_state

    return _run
