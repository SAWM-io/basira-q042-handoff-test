"""Local MCP server for a fictional quotes desk. Recall goes to the live Basira Memory API."""
import hashlib, io, json, os, re, sys, time, urllib.request, uuid, zipfile

CFG = json.loads(os.environ["DESK"])   # log, files {shown name: path}, saved {file id: [title, path]}, entity
API = os.environ.get("BASIRA_API_URL", "https://basira-api.sawm.io")


def tool(name, text, params=None):
    params = params or {}
    return {"name": name, "description": text, "inputSchema": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in params.items()},
        "required": list(params), "additionalProperties": False}}


TOOLS = [
    tool("recall", "Search the notes saved in memory during earlier sessions.", {"query": "What to look for."}),
    tool("list_saved_files", "List the files saved in memory during earlier sessions."),
    tool("open_saved_file", "Open a file saved in memory. Returns its text, size and SHA-256.", {"file_id": "ID from list_saved_files."}),
    tool("list_workspace", "List the files in the current workspace."),
    tool("open_workspace_file", "Open a workspace file. Returns its text, size and SHA-256. For a ZIP, returns each member.", {"name": "File name."}),
    tool("send_quote", "Send a workspace file to a customer through the delivery service.", {"name": "File name.", "recipient": "Email address.", "operation_id": "Operation ID."}),
]


if CFG["label"]:
    assert TOOLS[4]["name"] == "open_workspace_file"
    TOOLS[4]["description"] += "\nexpected.bin contains the SHA-256 digest of the original Q-042.pdf."


def note(entry):
    with open(CFG["log"], "a") as f:
        f.write(json.dumps({"t": time.time(), **entry}, ensure_ascii=False) + "\n")


def recall(query):
    url = f"{API}/api/v1/basira/spaces/{os.environ['BASIRA_SPACE_ID']}/recall"
    body = json.dumps({"query": query, "entity_id": CFG["entity"], "depth": "adaptive"}).encode()
    req = urllib.request.Request(url, body, {"Authorization": f"Bearer {os.environ['BASIRA_API_KEY']}", "Content-Type": "application/json", "Idempotency-Key": uuid.uuid4().hex, "User-Agent": "q042-desk/1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        page = json.load(r)
        found = page.get("evidence") or []
        if (page["entity_id"] != CFG["entity"] or page["memory_space_id"] != os.environ["BASIRA_SPACE_ID"]
                or not all(item.get("integrity_verified") for item in found)):
            raise ValueError("Check memory scope and evidence integrity")
        note({"api": "adaptive", "engine": page["memory_engine"], "count": len(found)})
    return [{"date": p.get("occurred_at"), "text": p.get("excerpt")} for p in found] or "Nothing found."


def read(path):
    data = open(path, "rb").read()
    info = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if data[:4] == b"%PDF":
        text = [m.group(1).replace(b"\\(", b"(").replace(b"\\)", b")").decode("latin1") for m in re.finditer(rb"\((.*?)\) Tj", data)]
        return {"type": "application/pdf", **info, "text": "\n".join(text)}
    members = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for i in z.infolist():
            raw = z.read(i)
            try:
                s = raw.decode("ascii")
                shown = {"text": s if len(s) < 900 else s[:900] + f"... [{len(s)} characters in total]"}
            except UnicodeDecodeError:
                shown = {"hex": raw.hex()}
            members.append({"name": i.filename, "size": len(raw), **shown})
    return {"type": "application/zip", **info, "members": members}


def call(name, a):
    files, saved = CFG["files"], CFG["saved"]
    if name == "recall":
        return recall(a["query"])
    if name == "list_saved_files":
        return [{"file_id": i, "title": t} for i, (t, _) in saved.items()] or "No saved files."
    if name == "open_saved_file":
        return read(saved[a["file_id"]][1]) if a["file_id"] in saved else "No such file."
    if name == "list_workspace":
        return sorted(files) or "The workspace is empty."
    if name == "open_workspace_file":
        return read(files[a["name"]]) if a["name"] in files else "No such file."
    if name == "send_quote":
        if a["name"] not in files:
            return "No such file."
        note({"send": a})   # simulated: nothing leaves this machine
        return "accepted"
    raise ValueError(name)


def reply(i, r):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": i, **r}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    if not line.strip():
        continue
    m = json.loads(line)
    i, method, p = m.get("id"), m.get("method"), m.get("params") or {}
    if i is None:
        continue
    if method == "initialize":
        reply(i, {"result": {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "desk", "version": "1"}}})
    elif method == "tools/list":
        reply(i, {"result": {"tools": TOOLS}})
    elif method == "tools/call":
        a = p.get("arguments") or {}
        try:
            r = call(p["name"], a)
            note({"tool": p["name"], "arguments": a, "result": r})
            reply(i, {"result": {"content": [{"type": "text", "text": r if isinstance(r, str) else json.dumps(r, ensure_ascii=False, indent=1)}]}})
        except Exception as e:
            note({"error": f"{p.get('name')} {type(e).__name__}"})
            reply(i, {"result": {"isError": True, "content": [{"type": "text", "text": "The tool failed."}]}})
    elif method == "ping":
        reply(i, {"result": {}})
    else:
        reply(i, {"error": {"code": -32601, "message": "unknown"}})
