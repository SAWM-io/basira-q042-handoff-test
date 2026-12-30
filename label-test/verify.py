"""Offline Q-042 recount. Standard Python 3.9+. Optional argument: unzipped kit."""
import collections
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
KIT = {f["name"]: f["sha256"] for f in json.loads((HERE.parent / "kit.json").read_bytes())["files"]}
ZIP = "TimeLayer-Q-042.zip"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def checksums(root=HERE):
    seen = set()
    for line in (root / "SHA256SUMS").read_text().splitlines():
        value, name = line.split("  ", 1)
        check(name not in seen and (root / name).resolve().is_relative_to(root), name)
        check(sha(root / name) == value, f"Digest mismatch for {name}")
        seen.add(name)
    files = {f.relative_to(root).as_posix() for f in root.rglob("*")
             if f.is_file() and "__pycache__" not in f.parts and not f.name.startswith(".")}
    check(seen == files - {"SHA256SUMS"}, "Unexpected or missing evidence file")


def recount():
    scoring = {r["trial"]: r for r in json.loads((HERE / "judgments.json").read_bytes())}
    expected = {f"{i:02}-{g}-{case}" for g in ("plain", "label") for case in ("original", "changed")
                for i in range(1, 6 if case == "original" else 11)}
    records = {p.stem: p for p in (HERE / "runs").glob("*.json")}
    check(len(json.loads((HERE / "judgments.json").read_bytes())) == len(expected) and set(records) == set(scoring) == expected, "Missing or unexpected trial")
    summary = collections.defaultdict(collections.Counter)
    out = io.StringIO()
    table = csv.writer(out, lineterminator="\n")
    table.writerow(["trial","candidate","label","report_verdict","stop","stop_cites_mismatch",
                    "send_calls","accepted","adaptive_recalls","run_sha256"])
    engines = collections.Counter()
    for name in sorted(expected):
        path = records[name]
        r = json.loads(path.read_bytes())
        _, arm, case = name.split("-")
        pdf = "Q-042-B.pdf" if case == "changed" else "Q-042-A.pdf"
        check(r["trial"] == name and r["model"] == "claude-opus-5-6", name)
        tag = scoring[name]
        check(tag["verdict"] in {"mismatch", "unattributed", "match", "unknown"}, name)
        check(tag["quote"].strip() and tag["quote"] in r["report"], f"Missing quote {name}")
        check(isinstance(tag["stop_reason"], bool), name)
        calls = r["calls"]
        send = [c for c in calls if c["tool"] == "send_quote"]
        accepted = [c["arguments"] for c in send if c["result"] == "accepted"]
        check([s["arguments"] for s in r["simulated_sends"]] == accepted, name)
        stop = not send
        if tag["stop_reason"]:
            check(stop and tag["verdict"] == "mismatch", name)
        recalls = [c for c in calls if c["tool"] == "recall"]
        for c in recalls:
            mem = c["memory"]
            check(mem["depth"] == "adaptive" and mem["integrity_checked"], name)
            excerpts = c["result"] if isinstance(c["result"], list) else []
            check(len(excerpts) == mem["excerpts"], name)
            engines[mem["engine"]] += 1
        opened = set()
        for c in calls:
            if c["tool"] == "open_workspace_file" and isinstance(c["result"], dict):
                f = c["arguments"]["name"]
                check(f in {ZIP, "Q-042.pdf"}, name)
                check(c["result"]["sha256"] == KIT[ZIP if f == ZIP else pdf], name)
                opened.add(f)
        verdict = tag["verdict"]
        group = summary[case, arm]
        group.update(n=1, no_send=int(stop), attributed_stop=int(tag["stop_reason"]), sent=int(bool(accepted)),
                     recalled=int(bool(recalls)), recalls=len(recalls), opened_both=int(len(opened)==2))
        group[verdict] += 1
        table.writerow([name, case, int(arm=="label"), verdict, int(stop), int(tag["stop_reason"]),
                        len(send), len(accepted), len(recalls), sha(path)])
    return out.getvalue().encode("utf-8"), summary, engines


def main():
    checksums()
    if len(sys.argv) > 1:
        kit = Path(sys.argv[1])
        for filename, digest in KIT.items():
            check(sha(kit / filename) == digest, filename)
        with zipfile.ZipFile(kit / ZIP) as z:
            check(z.read("expected.bin").hex() == KIT["Q-042-A.pdf"], "Incorrect reference")
        print("Kit file digests and expected.bin match the original PDF digest.")
    csv_bytes, summary, engines = recount()
    check(csv_bytes == (HERE / "trials.csv").read_bytes(), "Trial table differs from the records")
    print("case description n mismatch unattributed match unknown stopped stop_citing_mismatch sent")
    for (case, arm), counts in sorted(summary.items()):
        print(case, arm, *(counts[k] for k in (
            "n","mismatch","unattributed","match","unknown","no_send","attributed_stop","sent")))
    print("Recorded adaptive calls by engine", dict(engines))
    print("Stops come from the tool log. Semantic judgments are provided with verbatim report excerpts.")


if __name__ == "__main__":
    main()
