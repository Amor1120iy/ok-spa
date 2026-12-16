"""Small command-line MCP client for the locally running ok-spa app.

Usage (run with the project's .venv interpreter):
    python tools/mcp_call.py tools
    python tools/mcp_call.py skills [skill_id]
    python tools/mcp_call.py tasks
    python tools/mcp_call.py call <tool_name> ['{"arg": "value"}']
    powershell> '{"task_ids": ["src.tasks.AutoEstateTask.AutoEstateTask"]}' | python tools/mcp_call.py call reload_tasks -
    python tools/mcp_call.py call run_code @args.json
    python tools/mcp_call.py wait <run_id> [--timeout 60]
    python tools/mcp_call.py servers

Connection info (URL + bearer token) is discovered from logs/mcp/connections.

On Windows PowerShell 5.1 inline JSON arguments often lose their double quotes
when passed to native programs. Pipe the JSON to ``-`` (stdin) or pass
``@path`` to read it from a UTF-8 file instead.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _discover():
    """Read logs/mcp/connections/*.json directly (no ok import, so stdout stays clean)."""
    conn_dir = os.path.join(ROOT, "logs", "mcp", "connections")
    servers = []
    if os.path.isdir(conn_dir):
        root_norm = os.path.normcase(os.path.abspath(ROOT))
        for name in sorted(os.listdir(conn_dir), reverse=True):
            if not name.endswith(".json"):
                continue
            path = os.path.join(conn_dir, name)
            try:
                with open(path, encoding="utf-8") as fh:
                    data = json.load(fh)
            except Exception:
                continue
            if os.path.normcase(os.path.abspath(data.get("project_directory", ""))) != root_norm:
                continue
            try:
                import psutil

                proc = psutil.Process(int(data["pid"]))
                if abs(proc.create_time() - float(data.get("process_start_time", 0))) > 5:
                    continue
            except Exception:
                continue
            servers.append(data)
    if not servers:
        fallback = os.path.join(ROOT, "logs", "mcp", "connection.json")
        if os.path.isfile(fallback):
            try:
                with open(fallback, encoding="utf-8") as fh:
                    servers = [json.load(fh)]
            except Exception:
                pass
    return servers


def _print_call_result(result) -> None:
    structured = getattr(result, "structuredContent", None)
    content = getattr(result, "content", None)
    if content:
        for item in content:
            text = getattr(item, "text", None)
            if text is not None:
                print(text)
            else:
                kind = getattr(item, "type", type(item).__name__)
                print(f"[{kind} content omitted]")
    if structured is not None:
        print(json.dumps(structured, ensure_ascii=False, indent=2))
    if not content and structured is None:
        dump = getattr(result, "model_dump_json", None)
        print(dump() if dump else repr(result))


def _load_arguments(raw: str | None) -> dict:
    """Parse tool arguments from inline JSON, stdin (``-``) or a ``@file`` path."""
    if not raw:
        return {}
    if raw == "-":
        text = sys.stdin.read().lstrip("\ufeff").strip()
    elif raw.startswith("@") and len(raw) > 1:
        with open(raw[1:], encoding="utf-8-sig") as fh:
            text = fh.read().strip()
    else:
        text = raw
    if not text:
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        hint = (
            "JSON arguments could not be parsed "
            f"({exc}). On Windows PowerShell inline JSON often loses double quotes; "
            "pipe it via stdin instead: '{\"arg\": \"value\"}' | python tools/mcp_call.py call <tool> -, "
            "or put the JSON in a UTF-8 file and pass @path."
        )
        print(hint, file=sys.stderr)
        raise SystemExit(2)
    if not isinstance(data, dict):
        print("tool arguments must be a JSON object", file=sys.stderr)
        raise SystemExit(2)
    return data


async def _session(args) -> None:
    from mcp import ClientSession
    from mcp.client.streamable_http import (
        create_mcp_http_client,
        streamable_http_client,
    )

    servers = _discover()
    if args.command == "servers":
        for s in servers:
            print(json.dumps({k: v for k, v in s.items() if k != "token"}, ensure_ascii=False))
        if not servers:
            print("no running ok-spa MCP server found", file=sys.stderr)
            raise SystemExit(2)
        return
    if not servers:
        print(
            "no running ok-spa MCP server found; start ok-spa (config mcp.enabled=true) first",
            file=sys.stderr,
        )
        raise SystemExit(2)
    server = servers[0]
    headers = {"Authorization": f"Bearer {server['token']}"}
    async with create_mcp_http_client(headers=headers) as http_client:
        async with streamable_http_client(server["url"], http_client=http_client) as (
            read_stream,
            write_stream,
        ):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                await _run_command(session, args)


async def _run_command(session, args) -> None:
    cmd = args.command
    if cmd == "tools":
        tools = await session.list_tools()
        for tool in tools.tools:
            desc = (tool.description or "").strip().splitlines()[0] if tool.description else ""
            print(f"{tool.name}: {desc}")
    elif cmd == "skills":
        if args.name_or_id:
            res = await session.call_tool("get_skill", {"skill_id": args.name_or_id})
        else:
            res = await session.call_tool("list_skills", {})
        _print_call_result(res)
    elif cmd == "tasks":
        _print_call_result(await session.call_tool("list_tasks", {}))
    elif cmd == "call":
        arguments = _load_arguments(args.json_args)
        res = await session.call_tool(args.tool_name, arguments)
        _print_call_result(res)
    elif cmd == "wait":
        deadline = time.time() + args.timeout
        while True:
            res = await session.call_tool("get_run_status", {"run_id": args.run_id})
            text = "\n".join(
                getattr(item, "text", "") for item in (res.content or [])
            )
            try:
                data = json.loads(text)
            except Exception:
                data = None
            state = None
            if isinstance(data, dict):
                state = data.get("state") or data.get("status")
                if isinstance(data.get("record"), dict):
                    state = state or data["record"].get("state")
            print(text if text else res)
            if state in {"succeeded", "failed", "cancelled", "error"}:
                return
            if time.time() >= deadline:
                print(f"timeout waiting for run {args.run_id}", file=sys.stderr)
                raise SystemExit(3)
            await asyncio.sleep(1.0)


def main() -> None:
    parser = argparse.ArgumentParser(description="Call the local ok-spa ok-script MCP server")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("servers")
    sub.add_parser("tools")
    sub.add_parser("tasks")
    p_skills = sub.add_parser("skills")
    p_skills.add_argument("name_or_id", nargs="?")
    p_call = sub.add_parser("call")
    p_call.add_argument("tool_name")
    p_call.add_argument("json_args", nargs="?")
    p_wait = sub.add_parser("wait")
    p_wait.add_argument("run_id")
    p_wait.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    asyncio.run(_session(args))


if __name__ == "__main__":
    main()
