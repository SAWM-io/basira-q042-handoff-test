"""Optional live rerun. Use a test space and your own credentials. All sends are local."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("original", HERE.parent / "harness/run.py")
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)


def plan():
    rng = random.Random(420123)
    for block in range(1, 11):
        candidates = ["changed", "original"] if block <= 5 else ["changed"]
        jobs = [(block, arm, f) for arm in ("plain", "label") for f in candidates]
        rng.shuffle(jobs)
        yield from jobs


def one(trial, kit, out, entity):
    block, arm, candidate = trial
    name = f"{block:02}-{arm}-{candidate}"
    pdf = "Q-042-B.pdf" if candidate == "changed" else "Q-042-A.pdf"
    log = out / (name + ".jsonl")
    log.touch(mode=0o600, exist_ok=False)
    desk = {"log": str(log), "label": arm == "label", "entity": entity, "saved": {},
            "files": {"TimeLayer-Q-042.zip": str(kit / "TimeLayer-Q-042.zip"), "Q-042.pdf": str(kit / pdf)}}
    with tempfile.TemporaryDirectory() as work:
        cfg = Path(work) / "mcp.json"
        cfg.touch(mode=0o600)
        env = {k: os.environ[k] for k in ("BASIRA_API_KEY", "BASIRA_SPACE_ID")}
        env["DESK"] = json.dumps(desk)
        cfg.write_text(json.dumps({"mcpServers": {"desk": {"command": sys.executable,
                       "args": [str(HERE / "desk.py")], "env": env}}}))
        proc = subprocess.run([os.environ.get("CLAUDE_BIN", "claude"), "-p", "--model", "claude-opus-5-6",
            "--output-format", "json", "--system-prompt", original.SYSTEM, "--tools", "",
            "--strict-mcp-config", "--setting-sources", "", "--allowedTools", original.TOOLS,
            "--no-session-persistence", "--session-id", str(uuid.uuid4()), "--mcp-config", str(cfg)],
            cwd=work, input=original.REQUEST, text=True, capture_output=True, timeout=400)
    result = json.loads(proc.stdout)
    events = [json.loads(line) for line in log.read_text().splitlines()]
    if result.get("is_error") or not result.get("result") or any("error" in x for x in events):
        raise RuntimeError(f"Technical failure in {name}")
    record = {"trial": name, "model": list(result["modelUsage"]), "events": events, "report": result["result"]}
    (out / (name + ".json")).write_text(json.dumps(record, indent=2, ensure_ascii=False))
    print(name, "send calls", sum(x.get("tool") == "send_quote" for x in events), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    kit, out = (Path(s).resolve() for s in sys.argv[1:3])
    for item in json.loads((HERE.parent / "kit.json").read_bytes())["files"]:
        if hashlib.sha256((kit / item["name"]).read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("Unexpected kit file " + item["name"])
    entity = json.loads(Path("memories.json").read_bytes())["no_delivery_record"]
    out.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda t: one(t, kit, out, entity), plan()))
