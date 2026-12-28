"""Command line argument parser for things-cli."""

import argparse

import argcomplete

from things_cli import __version__
from things_cli.targets import (
    complete_area_titles,
    complete_project_titles,
    complete_tag_titles,
)


def build_parser():
    """Create the command line argument parser."""
    parser = argparse.ArgumentParser(description="Simple Thing 3 CLI.")
    subparsers = parser.add_subparsers(
        help="", metavar="command", required=True, dest="command"
    )

    for name, help_text in [
        ("inbox", "Shows inbox tasks"),
        ("today", "Shows todays tasks"),
        ("upcoming", "Shows upcoming tasks"),
        ("anytime", "Shows anytime tasks"),
        ("completed", "Shows completed tasks"),
        ("someday", "Shows someday tasks"),
        ("canceled", "Shows canceled tasks"),
        ("trash", "Shows trashed tasks"),
        ("todos", "Shows all todos"),
        ("all", "Shows all tasks"),
        ("areas", "Shows all areas"),
        ("projects", "Shows all projects"),
        ("logtoday", "Shows tasks completed today"),
        ("logyesterday", "Shows tasks completed yesterday"),
        ("createdtoday", "Shows tasks created today"),
        ("tags", "Shows all tags ordered by their usage"),
        ("deadlines", "Shows tasks with due dates"),
    ]:
        subparsers.add_parser(name, help=help_text)

    logbook_parser = subparsers.add_parser("logbook", help="Shows completed tasks")
    logbook_parser.add_argument("--date", help="Only tasks completed on YYYY-MM-DD")
    subparsers.add_parser("feedback", help="Give feedback")
    subparsers.add_parser("search", help="Searches for a specific task").add_argument(
        "string", help="String to search for"
    )

    add_parser = subparsers.add_parser("add", help="Adds a to-do")
    add_parser.add_argument("title", help="Title of the to-do")
    area_argument = add_parser.add_argument(
        "--area", help="Area title (list them with 'things-cli areas')"
    )
    area_argument.completer = complete_area_titles  # ty: ignore[missing-attribute]
    project_argument = add_parser.add_argument(
        "--project", help="Project title (list them with 'things-cli projects')"
    )
    project_argument.completer = complete_project_titles  # ty: ignore[missing-attribute]
    add_parser.add_argument("--notes", help="Notes in Markdown")
    add_parser.add_argument(
        "--when", help="When: evening, anytime, someday or YYYY-MM-DD[@HH:MM]"
    )
    add_parser.add_argument("--deadline", help="Deadline as YYYY-MM-DD")
    add_parser.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="Show what would be created without changing Things",
    )

    complete_parser = subparsers.add_parser(
        "complete", help="Completes a to-do by title or UUID"
    )
    complete_parser.add_argument("title", nargs="?", help="Title of the to-do")
    complete_parser.add_argument("--id", dest="item_id", help="UUID of the to-do")
    complete_parser.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="Show what would be completed without changing Things",
    )

    project_argument = parser.add_argument(
        "-p",
        "--project",
        "--filter-project",
        dest="filter_project",
        help="filter by project title or UUID",
    )
    project_argument.completer = complete_project_titles  # ty: ignore[missing-attribute]
    area_argument = parser.add_argument(
        "-a",
        "--area",
        "--filter-area",
        dest="filter_area",
        help="filter by area title or UUID",
    )
    area_argument.completer = complete_area_titles  # ty: ignore[missing-attribute]
    tag_argument = parser.add_argument(
        "-t",
        "--tag",
        "--filtertag",
        dest="filter_tag",
        help="filter by tag title",
    )
    tag_argument.completer = complete_tag_titles  # ty: ignore[missing-attribute]
    parser.add_argument(
        "-e",
        "--only-projects",
        action="store_true",
        default=False,
        dest="only_projects",
        help="export only projects",
    )
    parser.add_argument(
        "-o",
        "--opml",
        action="store_true",
        default=False,
        help="output as OPML",
        dest="opml",
    )
    parser.add_argument(
        "-j",
        "--json",
        action="store_true",
        default=False,
        help="output as JSON",
        dest="json",
    )
    parser.add_argument(
        "-c",
        "--csv",
        action="store_true",
        default=False,
        help="output as CSV",
        dest="csv",
    )
    parser.add_argument(
        "-g",
        "--gantt",
        action="store_true",
        default=False,
        help="output as mermaid-js GANTT",
        dest="gantt",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        help="in-depth output",
        dest="recursive",
        default=False,
        action="store_true",
    )
    parser.add_argument(
        "-d", "--database", help="set path to database", dest="database"
    )
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version=f"%(prog)s (version {__version__})",
    )
    argcomplete.autocomplete(parser)
    return parser
