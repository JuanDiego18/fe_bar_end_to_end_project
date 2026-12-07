"""Ask the Harvest Lane Genie space questions via the Conversation API and save answers + SQL + results as text evidence.
Usage: python3 tools/ask_genie.py <space_id> <out.md> "question 1" "question 2" ..."""
import json, subprocess, sys, time
PROFILE = "fe-bar-2"
def api(method, path, body=None):
    cmd = ["databricks", "api", method, path, "-p", PROFILE] + (["--json", json.dumps(body)] if body is not None else [])
    return json.loads(subprocess.run(cmd, capture_output=True, text=True).stdout or "{}")
space, out = sys.argv[1], sys.argv[2]
lines = ["# Genie evidence: questions asked through the Conversation API (same path the app uses)", ""]
for q in sys.argv[3:]:
    m = api("post", f"/api/2.0/genie/spaces/{space}/start-conversation", {"content": q})
    conv, mid = m["conversation_id"], m["message_id"]
    for _ in range(90):
        msg = api("get", f"/api/2.0/genie/spaces/{space}/conversations/{conv}/messages/{mid}")
        if msg.get("status") in ("COMPLETED", "FAILED", "CANCELLED"):
            break
        time.sleep(3)
    lines += [f"## Q: {q}", f"Status: {msg.get('status')}"]
    for att in msg.get("attachments", []):
        if "text" in att:
            lines += ["", "Answer: " + att["text"].get("content", "")]
        if "query" in att:
            lines += ["", f"Genie interpretation: {att['query'].get('description', '')}", "", "```sql", att["query"].get("query", ""), "```"]
            r = api("get", f"/api/2.0/genie/spaces/{space}/conversations/{conv}/messages/{mid}/attachments/{att['attachment_id']}/query-result")
            sr = r.get("statement_response", {})
            cols = [c["name"] for c in sr.get("manifest", {}).get("schema", {}).get("columns", [])]
            rows = sr.get("result", {}).get("data_array", []) or []
            if cols:
                lines += ["", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
                lines += ["| " + " | ".join("" if v is None else str(v) for v in row) + " |" for row in rows[:12]]
    lines.append("")
    print(q, "->", msg.get("status"))
open(out, "w").write("\n".join(lines))
