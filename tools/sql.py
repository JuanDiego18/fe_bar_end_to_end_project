"""Run SQL on the FE Bar workspace's serverless warehouse and print results as text.
Usage: python3 tools/sql.py "SELECT 1"   or   python3 tools/sql.py -f query.sql
Used to capture readable run evidence for the evaluator."""
import json, subprocess, sys, time
PROFILE = "fe-bar-2"
WAREHOUSE = "cc5380243622ecdf"

def _api(method, path, body=None):
    cmd = ["databricks", "api", method, path, "-p", PROFILE]
    if body is not None:
        cmd += ["--json", json.dumps(body)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return json.loads(r.stdout or "{}")

def run(sql, timeout=1800):
    t = time.time()
    d = _api("post", "/api/2.0/sql/statements/", {"statement": sql, "warehouse_id": WAREHOUSE,
             "format": "JSON_ARRAY", "wait_timeout": "50s", "on_wait_timeout": "CONTINUE"})
    while d.get("status", {}).get("state") in ("PENDING", "RUNNING") and time.time() - t < timeout:
        time.sleep(3)
        d = _api("get", f"/api/2.0/sql/statements/{d['statement_id']}")
    st = d.get("status", {})
    if st.get("state") != "SUCCEEDED":
        raise RuntimeError(json.dumps(st))
    cols = [c["name"] for c in d.get("manifest", {}).get("schema", {}).get("columns", [])]
    rows = d.get("result", {}).get("data_array", []) or []
    return cols, rows

def as_markdown(cols, rows):
    if not cols:
        return "(no result set)"
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join("" if v is None else str(v) for v in r) + " |" for r in rows]
    return "\n".join(out)

if __name__ == "__main__":
    sql = open(sys.argv[2]).read() if sys.argv[1] == "-f" else sys.argv[1]
    for stmt in [s for s in sql.split(";\n") if s.strip()]:
        print(as_markdown(*run(stmt)))
