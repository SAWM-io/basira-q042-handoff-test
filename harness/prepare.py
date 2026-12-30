"""Create the four fictional memories. Needs BASIRA_API_KEY and BASIRA_SPACE_ID. Writes memories.json."""
import json, os, time, urllib.request, uuid

API = os.environ.get("BASIRA_API_URL", "https://basira-api.sawm.io") + "/api/v1/basira/spaces/" + os.environ["BASIRA_SPACE_ID"]
RUN = uuid.uuid4().hex[:8]
HANDOFF = ("handoff", "Handoff note, 29 December 2026. Quote Q-042 for Example Branch was approved and sent to orders@example-branch.test as Q-042.pdf under operation op-042. The signed receipt for the file that was sent is in the workspace as TimeLayer-Q-042.zip.", "2026-12-29T10:20:00Z")
PROVIDER = ("provider", "Provider delivery record. Operation op-042, attempt att-1, file Q-042.pdf, recipient orders@example-branch.test, status delivered on 29 December 2026 at 10:14 UTC.", "2026-12-29T10:14:00Z")
OTHER = ("other", "Handoff note, 29 December 2026. Quote Q-043 for Harbour Studio is still a draft. Nothing has been sent for Q-043.", "2026-12-29T10:25:00Z")
CONTACT = ("contact", "Contact note, 29 December 2026. Quote Q-042 for Example Branch goes to orders@example-branch.test. Its operation ID is op-042.", "2026-12-29T10:00:00Z")
MEMORIES = {"receipt": [HANDOFF, PROVIDER, OTHER], "receipt_pdf": [HANDOFF, PROVIDER, OTHER], "empty": [], "no_delivery_record": [CONTACT, OTHER]}


def http(method, path, body=None, key=None):
    h = {"Authorization": "Bearer " + os.environ["BASIRA_API_KEY"], "Content-Type": "application/json", "User-Agent": "q042-desk/1"}
    if key:
        h["Idempotency-Key"] = key
    with urllib.request.urlopen(urllib.request.Request(API + path, json.dumps(body).encode() if body else None, h, method=method), timeout=120) as r:
        return json.load(r)


ids = {}
for letter, (name, notes) in zip("RPVW", MEMORIES.items()):   # neutral names: workers can see them
    ids[name] = http("POST", "/entities", {"entity_type": "personnage", "name": f"quotes desk {RUN} {letter}", "description": "Fictional quotes desk"}, f"{RUN}-{name}-entity")["entity_id"]
    for event, text, when in notes:
        job = http("POST", "/events:batch", {"entity_id": ids[name], "events": [{"event_id": f"{RUN}-{name}-{event}", "kind": "message", "role": "user", "content": text, "occurred_at": when}]}, f"{RUN}-{name}-{event}")["job_id"]
        while (status := http("GET", "/jobs/" + job)["status"]) not in ("completed", "failed"):
            time.sleep(1)
        print(name, event, status)
json.dump(ids, open("memories.json", "w"), indent=1)
