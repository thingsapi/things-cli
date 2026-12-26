"""Minimal MCP client for the `thingscli mcp` server bundled with Things."""

import json
import os
import select
import shlex
import shutil
import subprocess
import time

from things_cli import __version__
from things_cli.targets import normalize_title


THINGSCLI_ENV = "THINGSCLI"
DEFAULT_THINGSCLI = "/Applications/Things3.app/Contents/MacOS/thingscli"
MCP_PROTOCOL_VERSION = "2025-11-25"
RESPONSE_TIMEOUT = 20


class MCPError(Exception):
    """Raised when the Things MCP server is unavailable or returns an error."""


def find_thingscli():
    """Return the command prefix for the bundled thingscli helper."""
    override = os.environ.get(THINGSCLI_ENV)
    if override:
        command = shlex.split(override)
        if command:
            return command
    if os.path.exists(DEFAULT_THINGSCLI):
        return [DEFAULT_THINGSCLI]
    found = shutil.which("thingscli")
    if found:
        return [found]
    raise MCPError(
        f"thingscli not found (Things 3.26 or later is required); set {THINGSCLI_ENV}"
    )


class MCPClient:
    """Newline-delimited JSON-RPC client for `thingscli mcp`."""

    def __init__(self, command=None):
        """Set up the client with an optional thingscli command."""
        self.command = list(command) if command else find_thingscli()
        self.process = None
        self._buffer = b""
        self._next_id = 1

    def __enter__(self):
        """Start the server and return this client."""
        self.start()
        return self

    def __exit__(self, *_exc):
        """Stop the server."""
        self.close()

    def start(self):
        """Start the server and perform the MCP initialize handshake."""
        try:
            self.process = subprocess.Popen(  # pylint: disable=consider-using-with
                self.command + ["mcp"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=0,
            )
        except OSError as exc:
            raise MCPError(f"Could not start thingscli mcp: {exc}") from exc
        try:
            self._request(
                "initialize",
                {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "things-cli", "version": __version__},
                },
            )
            self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except Exception:
            self.close()
            raise

    def call(self, name, arguments=None):
        """Call a Things MCP tool and return its structured content."""
        result = self._request(
            "tools/call", {"name": name, "arguments": arguments or {}}
        )
        if result.get("isError"):
            raise MCPError(_result_text(result) or f"{name} failed")
        if "structuredContent" in result:
            return result["structuredContent"]
        text = _result_text(result)
        if not text:
            return {}
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise MCPError(f"Invalid response from {name}: {exc}") from exc

    def close(self):
        """Stop the server process."""
        process = self.process
        self.process = None
        if not process:
            return
        try:
            if process.stdin:
                process.stdin.close()
        except OSError:
            pass
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
        if process.stdout:
            process.stdout.close()

    def _send(self, message):
        if not self.process or not self.process.stdin:
            raise MCPError("thingscli mcp is not running")
        try:
            self.process.stdin.write(
                (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")
            )
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise MCPError(f"thingscli mcp closed the connection: {exc}") from exc

    def _request(self, method, params):
        request_id = self._next_id
        self._next_id += 1
        self._send(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": method,
                "params": params,
            }
        )
        deadline = time.time() + RESPONSE_TIMEOUT
        while True:
            message = self._read_message(deadline)
            if message.get("id") != request_id:
                continue
            if "error" in message:
                error = message["error"]
                if isinstance(error, dict):
                    error = error.get("message") or json.dumps(error)
                raise MCPError(str(error))
            return message.get("result", {})

    def _read_message(self, deadline):
        while True:
            if b"\n" in self._buffer:
                line, self._buffer = self._buffer.split(b"\n", 1)
                if line.strip():
                    try:
                        return json.loads(line.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        raise MCPError(
                            f"Invalid response from thingscli mcp: {exc}"
                        ) from exc
            remaining = deadline - time.time()
            if remaining <= 0:
                raise MCPError("Timed out waiting for thingscli mcp")
            if not self.process or not self.process.stdout:
                raise MCPError("thingscli mcp is not running")
            ready, _, _ = select.select([self.process.stdout], [], [], remaining)
            if not ready:
                continue
            chunk = os.read(self.process.stdout.fileno(), 65536)
            if not chunk:
                returncode = self.process.poll()
                raise MCPError(
                    f"thingscli mcp closed the connection (exit {returncode})"
                )
            self._buffer += chunk


def _result_text(result):
    parts = []
    for content in result.get("content", []):
        if isinstance(content, dict) and content.get("type") == "text":
            parts.append(content.get("text", ""))
    return "\n".join(parts).strip()


def find_items(client, **filters):
    """Find all matching items, following pagination."""
    items = []
    arguments = dict(filters)
    seen_cursors = set()
    while True:
        result = client.call("FindItems", arguments)
        items.extend(result.get("items", []))
        cursor = result.get("nextCursor")
        if not cursor:
            return items
        if cursor in seen_cursors:
            raise MCPError("thingscli returned the same pagination cursor twice")
        seen_cursors.add(cursor)
        arguments = {"cursor": cursor}


def _multiple_matches(label, title, items):
    lines = [f'Multiple {label} match "{title}", nothing changed:']
    for item in items:
        item_title = item.get("attributes", {}).get("title", "")
        lines.append(f"  {item.get('id', '?')}  {item_title}")
    return "\n".join(lines)


def _available_items_message(kind, title, items):
    lines = [f"{kind.capitalize()} not found: {title}", f"Available {kind}s:"]
    ordered = sorted(
        items,
        key=lambda item: normalize_title(item.get("attributes", {}).get("title", "")),
    )
    for item in ordered:
        item_title = item.get("attributes", {}).get("title", "")
        lines.append(f"  {item_title} ({item.get('id', '?')})")
    return "\n".join(lines)


def resolve_container(client, kind, title):
    """Resolve an area or project title to its id."""
    matches = find_items(client, types=[kind], title=title)
    wanted = normalize_title(title)
    exact = [
        item
        for item in matches
        if normalize_title(item.get("attributes", {}).get("title")) == wanted
    ]
    if not exact:
        available = find_items(client, types=[kind])
        if available:
            raise MCPError(_available_items_message(kind, title, available))
        raise MCPError(f"{kind.capitalize()} not found: {title}")
    if len(exact) > 1:
        raise MCPError(_multiple_matches(f"{kind}s", title, exact))
    return exact[0]["id"]


def add_todo(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    client,
    title,
    area=None,
    project=None,
    notes=None,
    when=None,
    deadline=None,
    dry_run=False,
):
    """Create a to-do through the Things MCP server and return it."""
    if area and project:
        raise MCPError("Use either --area or --project, not both")
    attributes = {"title": title}
    if area:
        attributes["list-id"] = resolve_container(client, "area", area)
    elif project:
        attributes["list-id"] = resolve_container(client, "project", project)
    if notes is not None:
        attributes["notes"] = notes
    if when is not None:
        attributes["when"] = when
    if deadline is not None:
        attributes["deadline"] = deadline
    arguments = {"items": [{"type": "to-do", "attributes": attributes}]}
    if dry_run:
        arguments["dryRun"] = True
    result = client.call("CreateOrUpdateItems", arguments)
    items = result.get("items", [])
    if len(items) != 1:
        raise MCPError("thingscli returned no created to-do")
    return items[0]


def complete_todo(client, title=None, item_id=None, dry_run=False):
    """Complete one open to-do by title or UUID."""
    target_id = item_id
    if not target_id:
        if not title:
            raise MCPError("Provide a to-do title or UUID")
        matches = find_items(client, types=["to-do"], title=title)
        if not matches:
            raise MCPError(f"No open to-do matches: {title}")
        if len(matches) > 1:
            raise MCPError(_multiple_matches("to-dos", title, matches))
        target_id = matches[0].get("id")
        if not target_id:
            raise MCPError("thingscli returned a to-do without an id")
    arguments = {
        "items": [
            {
                "type": "to-do",
                "id": target_id,
                "operation": "update",
                "attributes": {"completed": True},
            }
        ]
    }
    if dry_run:
        arguments["dryRun"] = True
    result = client.call("CreateOrUpdateItems", arguments)
    items = result.get("items", [])
    if len(items) != 1:
        raise MCPError("thingscli returned no completed to-do")
    return items[0]
