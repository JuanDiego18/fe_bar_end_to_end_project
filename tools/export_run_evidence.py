"""Export a Databricks job task run (notebook) to readable Markdown: every cell's code and its output.
The FE Bar evaluator reads text only, so this turns each real run into committed, readable evidence.
Usage: python3 tools/export_run_evidence.py <task_run_id> <output.md>"""
import base64, json, re, subprocess, sys, urllib.parse

PROFILE = "fe-bar-2"
run_id, out_path = sys.argv[1], sys.argv[2]
meta = json.loads(subprocess.run(["databricks", "jobs", "get-run", run_id, "-p", PROFILE, "-o", "json"],
                                 capture_output=True, text=True).stdout)
exp = json.loads(subprocess.run(["databricks", "jobs", "export-run", run_id, "--views-to-export", "CODE", "-p", PROFILE,
                                 "-o", "json"], capture_output=True, text=True).stdout)
html = exp["views"][0]["content"]
m = re.search(r"__DATABRICKS_NOTEBOOK_MODEL = '([^']+)'", html)
model = json.loads(urllib.parse.unquote(base64.b64decode(m.group(1)).decode("utf-8")))

lines = [f"# Run evidence: {model.get('name')}",
         f"- Job run: {meta.get('run_page_url')}",
         f"- Result: {meta['state'].get('result_state')} · started {meta.get('start_time')} (epoch ms) · "
         f"duration {round((meta.get('end_time', 0) - meta.get('start_time', 0)) / 1000)} s",
         "- Exported from the actual job run (code and outputs as text).", ""]
for i, cmd in enumerate(sorted(model.get("commands", []), key=lambda c: c.get("position", 0)), 1):
    code = cmd.get("command", "").rstrip()
    if code.startswith("%md"):
        lines += [code[3:].strip(), ""]
        continue
    lines += [f"## Cell {i}", "```python", code, "```"]
    res = cmd.get("results") or {}
    data = res.get("data")
    if res.get("type") == "listResults" and isinstance(data, list):
        # stdout/stderr chunks; drop noisy library log lines so the evidence stays readable
        text = "".join(d.get("data", "") for d in data if isinstance(d, dict) and d.get("name") != "stderr"
                       and isinstance(d.get("data"), str))
        text = "\n".join(l for l in re.sub(r"\x1b\[[0-9;]*m", "", text).splitlines()
                         if not l.startswith('{"ts"') and "UserWarning" not in l and "warnings.warn" not in l)
        if text.strip():
            lines += ["Output:", "```", text.strip()[:6000], "```"]
    elif res.get("type") == "table" and isinstance(data, list):
        schema = [s["name"] for s in res.get("schema", [])]
        lines += ["Output (table):", "", "| " + " | ".join(schema) + " |", "|" + "---|" * len(schema)]
        lines += ["| " + " | ".join(str(v).replace("\n", " ") for v in row) + " |" for row in data[:20]]
    elif isinstance(data, str) and data.strip():
        text = re.sub(r"<[^>]+>", "", data).strip()
        lines += ["Output:", "```", text[:6000], "```"]
    if cmd.get("errorSummary") or cmd.get("error"):
        lines += ["Error:", "```", re.sub(r"<[^>]+>", "", str(cmd.get("errorSummary") or cmd.get("error")))[:3000], "```"]
    lines.append("")
open(out_path, "w").write("\n".join(lines))
print(f"wrote {out_path} ({len(model.get('commands', []))} cells)")
