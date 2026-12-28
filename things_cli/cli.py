#!/usr/bin/env python3

"""A simple Python 3 CLI to read and write your Things app data."""

from datetime import datetime, timedelta
import json
import sys
import webbrowser

import things as api

from things_cli import formatters, mcp, targets
from things_cli.parser import build_parser


class ThingsCLI:  # pylint: disable=too-many-instance-attributes
    """A simple Python 3 CLI to read and write your Things app data."""

    print_json = False
    print_csv = False
    print_gantt = False
    print_opml = False
    database = None
    recursive = False
    filter_project = None
    filter_area = None
    filter_tag = None
    only_projects = None

    def __init__(self, database=None):
        """Initialize class."""
        self.database = database

    def print_tasks(self, tasks):
        """Print tasks in the selected output format."""
        if self.only_projects:
            for task in tasks:
                task["items"] = (
                    [
                        items
                        for items in task["items"]
                        if items["type"] in ["area", "project"]
                    ]
                    if task.get("items")
                    else []
                )
                for items in task["items"]:
                    items["items"] = (
                        [
                            sub_items
                            for sub_items in items["items"]
                            if sub_items["type"] in ["area", "project"]
                        ]
                        if items.get("items")
                        else []
                    )
        if self.print_json:
            print(json.dumps(tasks))
        elif self.print_opml:
            print(formatters.opml_dumps(tasks))
        elif self.print_csv:
            print(formatters.csv_dumps(tasks))
        elif self.print_gantt:
            print("gantt")
            print("  dateFormat  YYYY-MM-DD")
            print("  title       Things To-Dos")
            print("  excludes    weekends")
            print(formatters.gantt_dumps(tasks))
        else:
            print(formatters.txt_dumps(tasks), end="")

    @classmethod
    def print_unimplemented(cls, command):
        """Show warning that method is not yet implemented."""
        print(f"command '{command}' not implemented yet", file=sys.stderr)

    @classmethod
    def get_parser(cls):
        """Create command line argument parser."""
        return build_parser()

    def defaults(self):
        """Set default options for the things.py API."""
        return {
            "project": self.filter_project,
            "area": self.filter_area,
            "tag": self.filter_tag,
            "include_items": self.recursive,
            "filepath": self.database,
        }

    def _resolve_filters(self, args):
        """Resolve project and area filters from titles or UUIDs."""
        try:
            self.filter_project = (
                targets.resolve_target(
                    args.filter_project, "projects", self.database, "Project"
                )
                if args.filter_project
                else None
            )
            self.filter_area = (
                targets.resolve_target(args.filter_area, "areas", self.database, "Area")
                if args.filter_area
                else None
            )
        except targets.TargetError as exc:
            print(f"things-cli: {exc}", file=sys.stderr)
            sys.exit(1)
        self.filter_tag = args.filter_tag or None

    def main(self, args=None):
        """Start the main app."""
        if args is None:
            self.main(ThingsCLI.get_parser().parse_args())
            return
        self.print_json = args.json
        self.print_csv = args.csv
        self.print_gantt = args.gantt
        self.print_opml = args.opml
        self.database = args.database or self.database
        self._resolve_filters(args)
        self.only_projects = args.only_projects or None
        self.recursive = args.recursive
        defaults = self.defaults()

        if args.command in ("add", "complete"):
            self.parse_write_command(args)
        else:
            self.parse_command(defaults, args)

    def parse_write_command(self, args):
        """Handle a write command."""
        if args.command == "add":
            self.add_todo(args)
        else:
            self.complete_todo(args)

    def write_via_mcp(self, action, callback, dry_run=False):
        """Run a write command through the Things MCP server."""
        try:
            with mcp.MCPClient() as client:
                item = callback(client)
        except mcp.MCPError as exc:
            print(f"things-cli: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
        if self.print_json:
            print(json.dumps(item))
            return
        labels = {"create": ("Created", "Would create")}
        labels["complete"] = ("Completed", "Would complete")
        label = labels[action][1 if dry_run else 0]
        title = item.get("attributes", {}).get("title", "")
        item_id = item.get("id", "")
        suffix = "" if dry_run or not item_id else f" ({item_id})"
        print(f"{label}: {title}{suffix}")

    def add_todo(self, args):
        """Add a to-do through the Things MCP server."""
        self.write_via_mcp(
            "create",
            lambda client: mcp.add_todo(
                client,
                args.title,
                area=args.area,
                project=args.project,
                notes=args.notes,
                when=args.when,
                deadline=args.deadline,
                dry_run=args.dry_run,
            ),
            dry_run=args.dry_run,
        )

    def complete_todo(self, args):
        """Complete a to-do through the Things MCP server."""
        if bool(args.title) == bool(args.item_id):
            print(
                "things-cli: provide either a title or --id, not both",
                file=sys.stderr,
            )
            sys.exit(2)
        self.write_via_mcp(
            "complete",
            lambda client: mcp.complete_todo(
                client,
                title=args.title,
                item_id=args.item_id,
                dry_run=args.dry_run,
            ),
            dry_run=args.dry_run,
        )

    def _print_all(self, defaults):
        """Print all tasks grouped by list."""
        inbox = api.inbox(**defaults)
        today = api.today(**defaults)
        upcoming = api.upcoming(**defaults)
        anytime = api.anytime(**defaults)
        someday = api.someday(**defaults)
        logbook = api.logbook(**defaults)
        no_area = api.projects(**defaults)
        areas = api.areas(**defaults)
        structure = [
            {"title": "Inbox", "items": inbox},
            {"title": "Today", "items": today},
            {"title": "Upcoming", "items": upcoming},
            {"title": "Anytime", "items": anytime},
            {"title": "Someday", "items": someday},
            {"title": "Logbook", "items": logbook},
            {"title": "No Area", "items": no_area},
            {"title": "Areas", "items": areas},
        ]
        self.print_tasks(structure)

    def _print_log(self, command, defaults, args):
        """Print completed tasks for a relative or explicit date."""
        if command == "logtoday":
            stop_date = datetime.now().strftime("%Y-%m-%d")
            self.print_tasks(api.logbook(**defaults, stop_date=stop_date))
        elif command == "logyesterday":
            yesterday = datetime.now() - timedelta(days=1)
            self.print_tasks(
                api.logbook(**defaults, stop_date=yesterday.strftime("%Y-%m-%d"))
            )
        elif command == "logbook":
            if args.date:
                defaults = {**defaults, "stop_date": args.date}
            self.print_tasks(api.logbook(**defaults))
        else:
            self.print_tasks(api.last("1d"))

    def parse_command(self, defaults: dict, args):
        """Handle given command."""
        command = args.command
        if command == "tags":
            defaults.pop("tag")
            defaults.pop("project")
        if command in ["all", "areas"]:
            defaults.pop("area")
            defaults.pop("project")

        if command == "all":
            self._print_all(defaults)
        elif command in ["logtoday", "logyesterday", "logbook", "createdtoday"]:
            self._print_log(command, defaults, args)
        elif command == "anytime":
            self.print_tasks(api.anytime(type="to-do", **defaults))
        elif command == "upcoming":
            result = api.upcoming(**defaults)
            result.sort(key=lambda task: task["start_date"], reverse=False)
            self.print_tasks(result)
        elif command == "search":
            self.print_tasks(
                api.search(
                    args.string,
                    filepath=self.database,
                    include_items=self.recursive,
                )
            )
        elif command == "feedback":  # pragma: no cover
            webbrowser.open("https://github.com/thingsapi/things-cli/issues")
        elif command in dir(api):
            self.print_tasks(getattr(api, command)(**defaults))
        else:  # pragma: no cover
            ThingsCLI.print_unimplemented(command)
            sys.exit(3)


def main():
    """Start for CLI installation."""
    ThingsCLI().main()


if __name__ == "__main__":
    main()
