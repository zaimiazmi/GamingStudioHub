#!/usr/bin/env python3
"""codebase-memory: tiny offline MCP server (stdio, stdlib only) that maps GamingStudioHub.

Indexes files, Python functions/classes (ast), Flask routes (blueprint prefix + decorator), JS functions and
/api calls (regex). The index is rebuilt only when a file's mtime changes, so calls are instant.
Speaks MCP over stdio: newline-delimited JSON-RPC 2.0 (initialize, tools/list, tools/call, ping).
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", "tools", "raw", "exports", "backups", "references",
             "assets", ".pytest_cache"}
TEXT_EXT = {".py", ".js", ".html", ".css", ".md", ".json", ".command", ".txt", ".toml", ".yml", ".yaml"}
PROTOCOL = "2025-06-18"
JS_FUNC = re.compile(r"^\s*(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)|^\s*(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:\(([^)]*)\)|(\w+))\s*=>", re.M)
JS_API = re.compile(r"""api\(\s*[`"'](/api/[^`"'$]*)""")


# ---------- index ----------
_cache = {"stamp": None, "index": None}


def files():
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if any(part in SKIP_DIRS or part.startswith(".") and part not in (".claude", ".gitignore") for part in rel.parts[:-1]):
            continue
        if p.is_file() and (p.suffix in TEXT_EXT or p.name in ("CLAUDE.md", ".gitignore")):
            yield p, rel.as_posix()


def py_index(path, rel, src, idx):
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        idx["errors"].append("{}: {}".format(rel, e))
        return ""
    prefixes = {}  # blueprint var -> url_prefix
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and getattr(node.value.func, "id", "") == "Blueprint":
            pre = next((k.value.value for k in node.value.keywords if k.arg == "url_prefix" and isinstance(k.value, ast.Constant)), "")
            for t in node.targets:
                if isinstance(t, ast.Name):
                    prefixes[t.id] = pre
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = "class" if isinstance(node, ast.ClassDef) else "def"
            sig = "" if kind == "class" else "({})".format(", ".join(a.arg for a in node.args.args))
            doc = (ast.get_docstring(node) or "").strip().split("\n")[0]
            idx["symbols"].append({"name": node.name, "kind": kind, "file": rel, "line": node.lineno, "sig": sig, "doc": doc})
            for dec in getattr(node, "decorator_list", []):
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and isinstance(dec.func.value, ast.Name):
                    method = dec.func.attr.upper()
                    if method in ("GET", "POST", "PUT", "DELETE", "PATCH", "ROUTE") and dec.args and isinstance(dec.args[0], ast.Constant):
                        idx["routes"].append({"method": method, "path": prefixes.get(dec.func.value.id, "") + dec.args[0].value,
                                              "handler": node.name, "file": rel, "line": node.lineno})
    return (ast.get_docstring(tree) or "").strip().split("\n")[0]


def js_index(rel, src, idx):
    for m in JS_FUNC.finditer(src):
        name = m.group(1) or m.group(3)
        args = m.group(2) if m.group(1) else (m.group(4) if m.group(4) is not None else m.group(5) or "")
        idx["symbols"].append({"name": name, "kind": "js", "file": rel, "line": src.count("\n", 0, m.start()) + 1,
                               "sig": "({})".format(args.strip()), "doc": ""})
    for m in JS_API.finditer(src):
        idx["api_calls"].append({"path": m.group(1), "file": rel, "line": src.count("\n", 0, m.start()) + 1})
    first = src.lstrip().split("\n")[0]
    return first[2:].strip() if first.startswith("//") else ""


def index():
    entries = list(files())
    stamp = tuple((rel, p.stat().st_mtime_ns) for p, rel in entries)
    if stamp == _cache["stamp"]:
        return _cache["index"]
    idx = {"files": [], "symbols": [], "routes": [], "api_calls": [], "errors": []}
    for p, rel in entries:
        try:
            src = p.read_text("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        summary = py_index(p, rel, src, idx) if p.suffix == ".py" else js_index(rel, src, idx) if p.suffix == ".js" else ""
        if not summary and p.suffix == ".md":
            fm = re.match(r"---\n(.*?)\n---", src, re.S)
            desc = re.search(r"^description:\s*(.+)$", fm.group(1), re.M) if fm else None
            summary = desc.group(1).strip()[:160] if desc else next(
                (l.lstrip("# ").strip() for l in src.splitlines() if l.strip() and l.strip() != "---"), "")
        idx["files"].append({"file": rel, "lines": src.count("\n") + 1, "summary": summary})
    _cache.update(stamp=stamp, index=idx)
    return idx


# ---------- tools ----------
def t_overview(_):
    idx = index()
    out = ["# GamingStudioHub map ({} files, {} symbols, {} routes)".format(len(idx["files"]), len(idx["symbols"]), len(idx["routes"])), ""]
    for f in idx["files"]:
        out.append("- {} ({} lines){}".format(f["file"], f["lines"], " | " + f["summary"] if f["summary"] else ""))
    if idx["errors"]:
        out += ["", "Parse errors:"] + ["- " + e for e in idx["errors"]]
    return "\n".join(out)


def t_routes(args):
    q = (args.get("filter") or "").lower()
    rows = [r for r in index()["routes"] if q in r["path"].lower() or q in r["handler"].lower()]
    rows.sort(key=lambda r: (r["path"], r["method"]))
    return "\n".join("{:6} {:40} -> {}() {}:{}".format(r["method"], r["path"], r["handler"], r["file"], r["line"]) for r in rows) or "No routes match."


def t_find(args):
    q = (args.get("name") or "").lower()
    if not q:
        return "Give a name (substring, case-insensitive)."
    idx = index()
    hits = [s for s in idx["symbols"] if q in s["name"].lower()]
    out = ["{} {}{}  {}:{}{}".format(s["kind"], s["name"], s["sig"], s["file"], s["line"], "  # " + s["doc"] if s["doc"] else "") for s in hits[:60]]
    calls = [c for c in idx["api_calls"] if q in c["path"].lower()]
    out += ["api call {}  {}:{}".format(c["path"], c["file"], c["line"]) for c in calls[:30]]
    return "\n".join(out) or "No symbol matches '{}'.".format(q)


def t_outline(args):
    rel = (args.get("path") or "").strip().lstrip("/")
    idx = index()
    if not any(f["file"] == rel for f in idx["files"]):
        near = [f["file"] for f in idx["files"] if rel and rel.split("/")[-1] in f["file"]]
        return "Not indexed: {}{}".format(rel, ("\nDid you mean: " + ", ".join(near[:8])) if near else "")
    syms = sorted((s for s in idx["symbols"] if s["file"] == rel), key=lambda s: s["line"])
    routes = {(r["file"], r["line"]): r for r in idx["routes"]}
    out = ["# " + rel]
    for s in syms:
        r = routes.get((s["file"], s["line"]))
        out.append("{:>4}  {} {}{}{}{}".format(s["line"], s["kind"], s["name"], s["sig"],
                                              "  [{} {}]".format(r["method"], r["path"]) if r else "", "  # " + s["doc"] if s["doc"] else ""))
    return "\n".join(out) if syms else "# {}\n(no functions/classes; use search for content)".format(rel)


def t_search(args):
    q = args.get("query") or ""
    if not q:
        return "Give a query."
    limit = min(int(args.get("limit") or 40), 200)
    out = []
    for p, rel in files():
        try:
            for i, line in enumerate(p.read_text("utf-8").splitlines(), 1):
                if q.lower() in line.lower():
                    out.append("{}:{}: {}".format(rel, i, line.strip()[:200]))
                    if len(out) >= limit:
                        return "\n".join(out) + "\n… (limit reached)"
        except (OSError, UnicodeDecodeError):
            continue
    return "\n".join(out) or "No matches."


TOOLS = {
    "overview": (t_overview, "Map of the whole repo: every indexed file with line count and one-line summary. Call this first.", {}),
    "list_routes": (t_routes, "All Flask API routes (method, full path, handler, file:line).",
                    {"filter": {"type": "string", "description": "Optional substring of path or handler"}}),
    "find_symbol": (t_find, "Find Python/JS functions, classes and frontend /api calls by name substring.",
                    {"name": {"type": "string", "description": "Name or path substring, case-insensitive"}}),
    "file_outline": (t_outline, "Outline of one file: functions/classes with line numbers, signatures, routes.",
                     {"path": {"type": "string", "description": "Repo-relative path, e.g. app/media.py"}}),
    "search": (t_search, "Case-insensitive text search across indexed files (file:line: text).",
               {"query": {"type": "string"}, "limit": {"type": "integer", "description": "Max hits (default 40)"}}),
}
REQUIRED = {"find_symbol": ["name"], "file_outline": ["path"], "search": ["query"]}


# ---------- MCP stdio (JSON-RPC 2.0) ----------
def reply(mid, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": mid}
    msg["error" if error else "result"] = error or result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(req):
    method, mid, params = req.get("method"), req.get("id"), req.get("params") or {}
    if mid is None:  # notification (e.g. notifications/initialized)
        return
    if method == "initialize":
        reply(mid, {"protocolVersion": params.get("protocolVersion") or PROTOCOL, "capabilities": {"tools": {}},
                    "serverInfo": {"name": "codebase-memory", "version": "1.0.0"},
                    "instructions": "Offline map of GamingStudioHub. Call overview first, then list_routes / find_symbol / "
                                    "file_outline / search instead of reading whole files."})
    elif method == "ping":
        reply(mid, {})
    elif method == "tools/list":
        reply(mid, {"tools": [{"name": n, "description": d,
                               "inputSchema": {"type": "object", "properties": props, "required": REQUIRED.get(n, [])}}
                              for n, (_, d, props) in TOOLS.items()]})
    elif method == "tools/call":
        name = params.get("name")
        if name not in TOOLS:
            return reply(mid, error={"code": -32602, "message": "Unknown tool: {}".format(name)})
        try:
            text, err = TOOLS[name][0](params.get("arguments") or {}), False
        except Exception as e:  # surfaced to the client as a tool error
            text, err = "Error: {}".format(e), True
        reply(mid, {"content": [{"type": "text", "text": text}], "isError": err})
    else:
        reply(mid, error={"code": -32601, "message": "Method not found: {}".format(method)})


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            reply(None, error={"code": -32700, "message": "Parse error"})
            continue
        for r in req if isinstance(req, list) else [req]:
            handle(r)


if __name__ == "__main__":
    if "--print" in sys.argv:  # quick CLI check: python local_code_memory.py --print
        print(t_overview({}))
        print("\n## Routes\n" + t_routes({}))
    else:
        main()
