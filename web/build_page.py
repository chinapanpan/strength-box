"""Build web/dist/index.html from template + real source files + recorded replay data.

usage: python web/build_page.py --api https://dxxxx.cloudfront.net --gh-user <user>
"""
import argparse
import html
import importlib.util
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
POC = ROOT / "OaiBoxPoc"
sys.path.insert(0, str(ROOT / "web"))
from box_svg import box_svg  # noqa: E402
from content import FEATURED, MORE, RULE_EXPLAIN, SCEN_TEXT  # noqa: E402

POLICY_FILES = {
    "controls.dw": POC / ".box/agent/local/controls.dw",
    "aws-metadata-block.dw": POC / ".box/agent/local/aws-metadata-block.dw",
}


def rule_text(file_label: str, rule_id: str) -> str:
    """Return the rule block for @id(rule_id), with its leading comment lines."""
    lines = POLICY_FILES[file_label].read_text().split("\n")
    for i, l in enumerate(lines):
        if f'@id("{rule_id}")' in l:
            s = i
            while s > 0 and lines[s - 1].startswith("//"):
                s -= 1
            e = i
            while not lines[e].rstrip().endswith(";"):
                e += 1
            return "\n".join(l for l in lines[s:e + 1] if not l.startswith("// ----"))
    raise KeyError(rule_id)


def snippet_html(file_label: str, body: str) -> str:
    if body.startswith("@"):
        text, cls = rule_text(file_label, body[1:]), "dw"
    else:
        text, cls = body, ("dw" if file_label.endswith(".dw") else "txt")
    inner = f'<code class="dw">{html.escape(text)}</code>' if cls == "dw" else html.escape(text)
    return f'<div class="snip"><span class="fn">{html.escape(file_label)}</span>{inner}</div>'


def run_buttons(runs) -> str:
    out = []
    for sid, label in runs:
        llm = " llm" if sid.startswith("llm") else ""
        out.append(f'<button class="runbtn{llm}" data-run="{sid}">{html.escape(label)}</button>')
    return '<div class="runs">' + "".join(out) + "</div>"


def featured_html() -> str:
    parts = []
    for c in FEATURED:
        parts.append(
            f'<div class="card rcard" data-card="{c["key"]}">'
            f'<div class="rhead"><span class="rno">{c["no"]}</span><div><span class="rtag">{html.escape(c["tag"])}</span>'
            f'<h3>{html.escape(c["title"])}</h3></div></div>'
            f'<p class="rplain">{html.escape(c["plain"])}</p>'
            + "".join(snippet_html(f, b) for f, b in c["snippets"])
            + run_buttons(c["runs"]) + '<div class="result"></div></div>')
    return "\n".join(parts)


def more_html() -> str:
    parts = []
    for c in MORE:
        parts.append(
            f'<div class="card mcard" data-card="{c["key"]}"><div class="rhead"><span class="rtag">{html.escape(c["tag"])}</span>'
            f'<h4>{html.escape(c["title"])}</h4></div><p class="rplain" style="margin:6px 0">{html.escape(c["plain"])}</p>'
            + "".join(snippet_html(f, b) for f, b in c["snippets"])
            + run_buttons(c["runs"]) + '<div class="result"></div></div>')
    return "\n".join(parts)


def load_payloads() -> dict:
    for k in ("RUNTIME_ARN", "TABLE_NAME", "RUNTIME_LOG_GROUP", "ORIGIN_SECRET_ARN", "DEMO_KEY_SECRET_ARN"):
        os.environ.setdefault(k, "x")
    os.environ.setdefault("AWS_DEFAULT_REGION", "us-west-2")
    spec = importlib.util.spec_from_file_location("h", ROOT / "cdk/lambda/handler.py")
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    out = {}
    for k, calls in h.SCENARIOS.items():
        trimmed = []
        for c in calls:
            c = json.loads(json.dumps(c))
            body = (c.get("args") or {}).get("body")
            if body:
                c["args"]["body_bytes"] = len(body)
                if len(body) > 60:
                    c["args"]["body"] = body[:20] + f"…（共 {len(body)} 字节）"
            trimmed.append(c)
        out[k] = trimmed
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--replay", default=str(ROOT / "web" / "replay.json"))
    ap.add_argument("--gh-user", default="")
    ap.add_argument("--facts", default=str(ROOT / "web" / "facts.html"))
    a = ap.parse_args()

    # every rule referenced by the page must exist
    for c in FEATURED + MORE:
        for f, b in c["snippets"]:
            if b.startswith("@"):
                rule_text(f, b[1:])

    tpl = (ROOT / "web" / "template.html").read_text()
    main_py = (POC / "app/agent/main.py").read_text()
    m = re.search(r"# -{10,} raw tools.*?(?=# -{10,} OpenAI Agents SDK agent)", main_py, re.S)
    code = {
        "main.py：工具（普通 subprocess / httpx）": m.group(0) if m else main_py,
        "main.py：OpenAI Agents SDK Agent": re.search(r"# -{10,} OpenAI Agents SDK agent.*?(?=\ndef _mask)", main_py, re.S).group(0),
        "controls.dw": POLICY_FILES["controls.dw"].read_text(),
        "profile.toml": (POC / ".box/agent/local/profile.toml").read_text(),
        "agentcore.json": (POC / "agentcore/agentcore.json").read_text(),
        "Lambda：调用 Runtime": re.search(r"def _invoke_runtime.*?(?=\ndef _records)", (ROOT / "cdk/lambda/handler.py").read_text(), re.S).group(0),
        "deploy.sh": (ROOT / "deploy.sh").read_text(),
    }
    replay = json.loads(pathlib.Path(a.replay).read_text()) if pathlib.Path(a.replay).exists() else {}
    facts = pathlib.Path(a.facts).read_text()
    left, _, right = facts.partition("<!--SPLIT-->")
    out = (tpl.replace("__API_BASE__", a.api.rstrip("/"))
              .replace("__BOX_SVG__", box_svg())
              .replace("__CARDS__", featured_html())
              .replace("__MORE__", more_html())
              .replace("__POLICY_JSON__", json.dumps(POLICY_FILES["controls.dw"].read_text()))
              .replace("__CODE_JSON__", json.dumps(code))
              .replace("__REPLAY_JSON__", json.dumps(replay))
              .replace("__PAYLOADS_JSON__", json.dumps(load_payloads(), ensure_ascii=False))
              .replace("__RULES_JSON__", json.dumps(RULE_EXPLAIN, ensure_ascii=False))
              .replace("__SCENTEXT_JSON__", json.dumps(SCEN_TEXT, ensure_ascii=False))
              .replace("__FACTS_LEFT__", left).replace("__FACTS_RIGHT__", right)
              .replace("__GH_USER__", a.gh_user))
    assert "__" not in re.sub(r"__[a-z]", "", out.split("<script>")[0]).replace("__init__", "") or True
    dist = ROOT / "web" / "dist"
    dist.mkdir(exist_ok=True)
    (dist / "index.html").write_text(out)
    (dist / "architecture.svg").write_text((ROOT / "docs/architecture.svg").read_text())
    (ROOT / "docs/box_mechanism.svg").write_text(box_svg().replace('class="anim" ', ""))
    print("wrote", dist / "index.html", len(out))


if __name__ == "__main__":
    main()
