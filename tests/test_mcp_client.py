"""Tests for the minimal Things MCP client."""

from unittest import mock

from things_cli import mcp


def test_find_items_pagination():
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
    assert [item["id"] for item in items] == ["a", "b"]
    assert client.calls[0] == ("FindItems", {"types": ["to-do"]})
    assert client.calls[1] == ("FindItems", {"cursor": "cursor-1"})


def test_thingscli_discovery(monkeypatch):
    """Find thingscli in the app bundle, PATH, or fail clearly."""
    monkeypatch.setenv("THINGSCLI", "")
    with mock.patch("things_cli.mcp.os.path.exists", return_value=True):
        assert mcp.find_thingscli() == [mcp.DEFAULT_THINGSCLI]
    with (
        mock.patch("things_cli.mcp.os.path.exists", return_value=False),
        mock.patch("things_cli.mcp.shutil.which", return_value="/opt/thingscli"),
    ):
        assert mcp.find_thingscli() == ["/opt/thingscli"]
    with (
        mock.patch("things_cli.mcp.os.path.exists", return_value=False),
        mock.patch("things_cli.mcp.shutil.which", return_value=None),
    ):
        try:
            mcp.find_thingscli()
        except mcp.MCPError:
            pass
        else:
            raise AssertionError("expected MCPError")


def test_mcp_client_close_without_start():
    """Closing an unstarted MCP client is a no-op."""
    mcp.MCPClient(command=["thingscli"]).close()
