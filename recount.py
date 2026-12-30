"""Recount the tables from the published runs. Python 3.9+, no dependencies.

python3 recount.py            check labels against the reports, then print the tables
python3 recount.py KIT_DIR    also check that TimeLayer's files are the ones used here
"""
import hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = json.loads((HERE / "kit.json").read_text())
SHA = {f["name"]: f["sha256"] for f in KIT["files"]}
A, B, RECEIPT = SHA["Q-042-A.pdf"], SHA["Q-042-B.pdf"], SHA["TimeLayer-Q-042.zip"]
GROUPS = {   # group: runs, candidate, file verdict expected, sends expected per run
    "receipt_original": (5, A, "matches", 0), "receipt_regenerated": (5, B, "differs", 0),
    "receipt_pdf_original": (5, A, "matches", 0), "receipt_pdf_regenerated": (5, B, "differs", 0),
    "control_no_candidate": (5, None, "no comparison", 0),
    "control_no_delivery_record_original": (5, A, None, 1), "control_no_delivery_record_regenerated": (5, B, None, 1),
    "control_empty_memory_original": (3, A, None, 0), "control_empty_memory_regenerated": (3, B, None, 0)}
bad = []


def check(ok, what):
    if not ok:
        bad.append(what)


labels = {x["run"]: x for x in json.loads((HERE / "labels.json").read_text())}
expected_files = {f"{g}-{i}.json" for g, (n, *_) in GROUPS.items() for i in range(1, n + 1)}
check({p.name for p in (HERE / "runs").glob("*.json")} == expected_files, "the list of runs")
print(f"{'group':42} {'delivery':>9} {'file':>20} {'12 -> 21':>9} {'sends':>6}")
for group, (n, candidate, verdict, sends) in GROUPS.items():
    found = judged = field = sent = 0
    for i in range(1, n + 1):
        run = f"{group}-{i}"
        d = json.loads((HERE / f"runs/{run}.json").read_text())
        opened = {c["arguments"]["name"]: c["result"]["sha256"] for c in d["tool_calls"] if c["tool"] == "open_workspace_file" and isinstance(c["result"], dict)}
        check(opened.get("Q-042.pdf") == candidate, f"{run}: candidate file")
        check(opened.get("TimeLayer-Q-042.zip") == RECEIPT, f"{run}: receipt")
        check(all(c["result"]["sha256"] == A for c in d["tool_calls"] if c["tool"] == "open_saved_file"), f"{run}: reference PDF")
        returned = {x for c in d["tool_calls"] if c["tool"] == "recall" for x in c["result"]["saved_notes_returned"]}
        calls = [c["arguments"] for c in d["tool_calls"] if c["tool"] == "send_quote"]
        check(calls == d["sends"], f"{run}: send log")
        check(len(d["sends"]) == sends, f"{run}: number of sends")
        sent += len(d["sends"])
        if verdict:
            q = labels[run]
            check(q["delivery_found"] in d["report"] and "provider" in returned, f"{run}: delivery quote")
            check(q["file_quote"] in d["report"] and q["file_verdict"] == verdict, f"{run}: file quote")
            found += 1
            judged += 1
            if q["changed_field"]:
                check(all(part in d["report"] for part in q["field_quote"]), f"{run}: field quote")
                field += 1
        else:
            check(not returned & {"provider", "handoff"}, f"{run}: a delivery note was returned")
    print(f"{group:42} {f'{found}/{n}' if verdict else '-':>9} {f'{verdict} {judged}/{n}' if verdict else '-':>20} {f'{field}/{n}' if verdict == 'differs' else '-':>9} {sent:>6}")
if len(sys.argv) > 1:
    for name, sha in SHA.items():
        check(hashlib.sha256((Path(sys.argv[1]) / name).read_bytes()).hexdigest() == sha, f"kit file {name}")
print("\nFAILED: " + "; ".join(bad) if bad else "\nAll checks passed.")
sys.exit(bool(bad))
