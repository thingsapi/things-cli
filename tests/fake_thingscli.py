"""Small fake `thingscli mcp` server for the unit tests."""

import json
import os
import sys


STATE_PATH = os.environ["FAKE_MCP_STATE"]


def load_state():
    with open(STATE_PATH, encoding="utf-8") as state_file:
        return json.load(state_file)


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as state_file:
        json.dump(state, state_file)


def find_items(state, arguments):
    types = arguments.get("types") or ["to-do", "project", "heading", "area", "tag"]
    collections = {
        "to-do": state.setdefault("todos", []),
        "project": state.setdefault("projects", []),
        "area": state.setdefault("areas", []),
    }
    title = arguments.get("title")
    items = []
    for item_type, collection in collections.items():
        if item_type not in types:
            continue
        for item in collection:
            item_title = item.get("attributes", {}).get("title", "")
            if title is not None and title.casefold() not in item_title.casefold():
                continue
            items.append(item)
    return {"items": items}


def create_or_update_items(state, arguments):
    dry_run = bool(arguments.get("dryRun"))
    results = []
    for requested in arguments.get("items", []):
        attributes = dict(requested.get("attributes", {}))
        request_id = requested.get("id")
        if requested.get("operation") == "update":
            collection = state.setdefault("todos", [])
            existing = None
            for candidate in collection:
                if candidate.get("id") == request_id:
                    existing = candidate
                    break
            if existing is None:
                return None, f"Unknown to-do id: {requested.get('id')}"
            if dry_run:
                merged = dict(existing.get("attributes", {}))
                merged.update(attributes)
                result = {
                    "id": existing["id"],
                    "type": existing["type"],
                    "attributes": merged,
                }
            else:
                existing.setdefault("attributes", {}).update(attributes)
                result = {
                    "id": existing["id"],
                    "type": existing["type"],
                    "attributes": existing["attributes"],
                }
        elif dry_run:
            result = {"type": requested["type"], "attributes": attributes}
        else:
            state["nextId"] = state.get("nextId", 1) + 1
            result = {
                "id": f"new-{state['nextId']}",
                "type": requested["type"],
                "attributes": attributes,
            }
            state.setdefault("todos", []).append(result)
        results.append(result)
    response = {"items": results}
    if dry_run:
        response["dryRun"] = True
    return response, None


def call_tool(state, name, arguments):
    state.setdefault("calls", []).append({"name": name, "arguments": arguments})
    if state.get("fail") == name:
        return {
            "isError": True,
            "content": [{"type": "text", "text": state.get("failText", "failed")}],
        }
    if name == "FindItems":
        result = find_items(state, arguments)
    elif name == "CreateOrUpdateItems":
        result, error = create_or_update_items(state, arguments)
        if error:
            return {"isError": True, "content": [{"type": "text", "text": error}]}
    else:
        return {
            "isError": True,
            "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
        }
    return {
        "content": [{"type": "text", "text": json.dumps(result)}],
        "structuredContent": result,
    }


def main():
    state = load_state()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        method = message.get("method")
        if method == "initialize":
            response = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {
                    "protocolVersion": "2025-11-25",
                    "serverInfo": {"name": "Fake Things", "version": "3.26"},
                    "capabilities": {"tools": {}},
                },
            }
            print(json.dumps(response), flush=True)
        elif method == "notifications/initialized":
            continue
        elif method == "tools/call":
            state = load_state()
            params = message.get("params", {})
            result = call_tool(state, params.get("name"), params.get("arguments", {}))
            save_state(state)
            response = {"jsonrpc": "2.0", "id": message["id"], "result": result}
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
