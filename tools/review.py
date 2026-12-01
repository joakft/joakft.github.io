#!/usr/bin/env python3
"""Build a local, editable review page for a draft article.

    python3 tools/review.py drafts/<slug>/article.qmd

Writes drafts/<slug>/review.html (git-ignored). Open it in a browser: every
block has a delete checkbox, an editable text area and an optional note for
Claude. Export the result as JSON and apply it with tools/apply_review.py.
"""
import base64
import json
import mimetypes
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from draftlib import sha, split_blocks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def image_preview(text: str):
    m = re.match(r"!\[[^\]]*\]\(([^)\s]+)", text.strip())
    if not m:
        return None
    rel = m.group(1)
    while rel.startswith("../"):
        rel = rel[3:]
    p = ROOT / rel
    if not p.exists():
        return None
    mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    text = src.read_text(encoding="utf-8")
    blocks = split_blocks(text)
    title = ""
    for b in blocks:
        if b["id"] == "fm":
            m = re.search(r'^title:\s*"?(.*?)"?\s*$', b["text"], re.M)
            title = m.group(1) if m else ""
        b["sha"] = sha(b["text"])
        if b["kind"] == "image":
            b["preview"] = image_preview(b["text"])
    data = {
        "slug": src.parent.name,
        "file": str(src.relative_to(ROOT)),
        "title": title,
        "source_sha": sha(text),
        "built": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "blocks": blocks,
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = src.parent / "review.html"
    out.write_text(TEMPLATE.replace("__DATA__", payload), encoding="utf-8")
    print(f"{len(blocks)} blocks -> {out.relative_to(ROOT)}")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Review · draft</title>
<style>
  :root {
    --bg:#f4f5f8; --surface:#fbfbfd; --line:#e2e5eb; --line2:#cdd2dc;
    --fg:#2b2f3a; --body:#474c59; --muted:#7d8494; --accent:#3a6fe0;
    --del:#d6453d; --note:#c98a00; --ok:#3f8a3e;
    --mono: "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace;
    --sans: Inter, -apple-system, "Segoe UI", sans-serif;
  }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--body); font:15px/1.5 var(--sans); }
  header {
    position:sticky; top:0; z-index:10; background:rgba(244,245,248,.92);
    backdrop-filter: blur(10px); border-bottom:1px solid var(--line);
    padding:.7rem 1.2rem; display:flex; gap:.8rem; align-items:center; flex-wrap:wrap;
  }
  header h1 { font:600 .95rem var(--mono); color:var(--fg); margin:0; flex:1 1 260px; }
  header h1 small { display:block; font-weight:400; color:var(--muted); font-size:.72rem; }
  .counts { font:.78rem var(--mono); color:var(--muted); }
  .counts b { color:var(--fg); }
  button, .btn {
    font:500 .78rem var(--mono); border:1px solid var(--line2); background:var(--surface);
    color:var(--fg); border-radius:6px; padding:.35rem .7rem; cursor:pointer;
  }
  button:hover { border-color:var(--accent); color:var(--accent); }
  button.primary { background:var(--accent); border-color:var(--accent); color:#fff; }
  button.primary:hover { filter:brightness(.93); color:#fff; }
  button.ghost { border-color:transparent; background:transparent; color:var(--muted); padding:.2rem .45rem; }
  label.chk { font:.78rem var(--mono); color:var(--muted); display:flex; gap:.35rem; align-items:center; cursor:pointer; }
  main { max-width: 920px; margin: 1.2rem auto 6rem; padding: 0 1rem; }
  .help { font-size:.85rem; color:var(--muted); background:var(--surface); border:1px solid var(--line);
          border-radius:8px; padding:.7rem .9rem; margin-bottom:1rem; }
  .help code { font-family:var(--mono); background:#eceef3; padding:.05rem .3rem; border-radius:4px; color:#a626a4; }
  .block {
    display:grid; grid-template-columns: 84px 1fr; gap:.6rem; padding:.55rem .6rem;
    border:1px solid transparent; border-left:3px solid transparent; border-radius:8px; margin-bottom:.25rem;
  }
  .block:hover { background:var(--surface); border-color:var(--line); border-left-color:var(--line2); }
  .block.edited { border-left-color:var(--accent); background:var(--surface); }
  .block.noted  { border-left-color:var(--note); }
  .block.deleted { border-left-color:var(--del); background:#fdf0ee; }
  .block.deleted textarea { text-decoration:line-through; opacity:.5; }
  .gutter { font:.72rem var(--mono); color:var(--muted); padding-top:.45rem; }
  .gutter .id { display:block; margin-top:.2rem; opacity:.7; }
  textarea {
    width:100%; resize:none; overflow:hidden; border:1px solid var(--line); background:#fff;
    color:var(--fg); border-radius:6px; padding:.5rem .6rem; font:13px/1.55 var(--mono);
  }
  textarea:focus, input.note:focus { outline:2px solid rgba(58,111,224,.35); border-color:var(--accent); }
  .kind-heading textarea { font-weight:700; font-size:14px; background:#f9fafc; }
  .kind-frontmatter textarea { background:#f1f3f7; color:var(--muted); }
  .kind-code textarea, .kind-div textarea, .kind-table textarea { background:#f6f7fa; }
  .preview { max-width:100%; max-height:260px; border:1px solid var(--line); border-radius:8px; margin-bottom:.4rem; background:#fff; display:block; }
  .tools { display:flex; gap:.2rem; flex-wrap:wrap; margin-top:.25rem; opacity:.0; transition:opacity .12s; }
  .block:hover .tools, .block:focus-within .tools, .block.noted .tools, .block.has-add .tools { opacity:1; }
  input.note {
    width:100%; margin-top:.3rem; border:1px dashed var(--note); background:#fffaf0; border-radius:6px;
    padding:.35rem .6rem; font:13px var(--mono); color:var(--fg); display:none;
  }
  .noted input.note, input.note.open { display:block; }
  .added { margin-top:.4rem; display:flex; flex-direction:column; gap:.35rem; }
  .added .row { display:flex; gap:.4rem; align-items:flex-start; }
  .added textarea { border-color:var(--ok); background:#f5fbf5; }
  .added .tag { font:.7rem var(--mono); color:var(--ok); padding-top:.5rem; }
  .toast { position:fixed; bottom:1.2rem; left:50%; transform:translateX(-50%); background:var(--fg); color:#fff;
           font:.8rem var(--mono); padding:.5rem .9rem; border-radius:8px; opacity:0; transition:opacity .2s; pointer-events:none; }
  .toast.show { opacity:1; }
  #jsonbox { display:none; margin:1rem 0; }
  #jsonbox textarea { height:220px; overflow:auto; }
  .hidden { display:none !important; }
</style>
</head>
<body>
<header>
  <h1 id="title">Review<small id="sub"></small></h1>
  <span class="counts" id="counts"></span>
  <label class="chk"><input type="checkbox" id="onlyChanged"> changed only</label>
  <button id="btnReset" class="ghost">reset</button>
  <button id="btnShow">show JSON</button>
  <button id="btnCopy">copy JSON</button>
  <button id="btnDl" class="primary">download JSON</button>
</header>
<main>
  <div class="help">
    Tick <b>delete</b> to drop a block, edit the text directly, add a <code>✎ note</code> when you want
    <i>me</i> to rewrite something, or <code>+ paragraph below</code> to insert. Use <code>delete section</code> on a heading
    to drop everything under it. Changes autosave in this browser. When you're done,
    <b>download JSON</b> (or copy it) and tell Claude: <code>apply review</code>.
  </div>
  <div id="jsonbox"><textarea id="jsonout" readonly></textarea></div>
  <div id="blocks"></div>
</main>
<div class="toast" id="toast"></div>

<script>
const DATA = __DATA__;
const KEY = "review:" + DATA.slug + ":" + DATA.source_sha;
let S = { deleted:{}, edited:{}, notes:{}, added:{} };
try { S = Object.assign(S, JSON.parse(localStorage.getItem(KEY) || "{}")); } catch(e) {}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch(e) {} };
const $ = (s, el=document) => el.querySelector(s);
const el = (tag, cls, txt) => { const e=document.createElement(tag); if(cls) e.className=cls; if(txt!=null) e.textContent=txt; return e; };
const grow = ta => { ta.style.height="auto"; ta.style.height=(ta.scrollHeight+2)+"px"; };
const level = b => b.kind==="heading" ? (b.text.match(/^#+/)||[""])[0].length : 99;

$("#title").firstChild.textContent = DATA.title || DATA.slug;
$("#sub").textContent = DATA.file + " · built " + DATA.built;

const rows = {};
const container = $("#blocks");

DATA.blocks.forEach((b, idx) => {
  const row = el("div", "block kind-" + b.kind);
  row.id = "blk-" + b.id;
  const gutter = el("div", "gutter");
  let chk = null;
  if (b.kind !== "frontmatter") {
    const lab = el("label", "chk");
    chk = document.createElement("input"); chk.type = "checkbox";
    chk.checked = !!S.deleted[b.id];
    lab.append(chk, document.createTextNode("delete"));
    gutter.append(lab);
  }
  gutter.append(el("span", "id", b.id + " · " + b.kind));
  const body = el("div", "body");
  if (b.preview) { const im = el("img", "preview"); im.src = b.preview; body.append(im); }
  const ta = document.createElement("textarea");
  ta.rows = 1;
  ta.value = (b.id in S.edited) ? S.edited[b.id] : b.text;
  ta.spellcheck = true;
  body.append(ta);
  const tools = el("div", "tools");
  const bNote = el("button", "ghost", "✎ note");
  const bAdd = el("button", "ghost", "+ paragraph below");
  tools.append(bNote, bAdd);
  let bSec = null;
  if (b.kind === "heading") { bSec = el("button", "ghost", "delete section"); tools.append(bSec); }
  body.append(tools);
  const note = document.createElement("input");
  note.className = "note"; note.placeholder = "note for Claude: rewrite / expand / shorten / verify this…";
  note.value = S.notes[b.id] || "";
  body.append(note);
  const added = el("div", "added");
  body.append(added);
  row.append(gutter, body);
  container.append(row);
  rows[b.id] = { row, ta, note, chk, added, b };

  const renderAdded = () => {
    added.innerHTML = "";
    (S.added[b.id] || []).forEach((txt, i) => {
      const r = el("div", "row");
      r.append(el("span", "tag", "+new"));
      const t = document.createElement("textarea"); t.value = txt; t.placeholder = "new paragraph (markdown)…";
      t.addEventListener("input", () => { S.added[b.id][i] = t.value; grow(t); update(); });
      const x = el("button", "ghost", "✕");
      x.onclick = () => { S.added[b.id].splice(i, 1); if(!S.added[b.id].length) delete S.added[b.id]; renderAdded(); update(); };
      r.append(t, x); added.append(r); setTimeout(() => grow(t));
    });
  };
  renderAdded();

  ta.addEventListener("input", () => {
    if (ta.value === b.text) delete S.edited[b.id]; else S.edited[b.id] = ta.value;
    grow(ta); update();
  });
  note.addEventListener("input", () => { if (note.value.trim()) S.notes[b.id] = note.value; else delete S.notes[b.id]; update(); });
  bNote.onclick = () => { note.classList.toggle("open"); note.focus(); };
  bAdd.onclick = () => { (S.added[b.id] = S.added[b.id] || []).push(""); renderAdded(); update(); const l = added.querySelectorAll("textarea"); l[l.length-1].focus(); };
  if (chk) chk.addEventListener("change", () => { if (chk.checked) S.deleted[b.id] = true; else delete S.deleted[b.id]; update(); });
  if (bSec) bSec.onclick = () => {
    const lv = level(b); const ids = [b.id];
    for (let j = idx + 1; j < DATA.blocks.length; j++) { const n = DATA.blocks[j]; if (level(n) <= lv) break; ids.push(n.id); }
    const allDeleted = ids.every(id => S.deleted[id]);
    ids.forEach(id => { if (allDeleted) delete S.deleted[id]; else S.deleted[id] = true; rows[id].chk.checked = !allDeleted; });
    update(); toast(allDeleted ? "section restored" : ids.length + " blocks marked for deletion");
  };
});

function changed() {
  const out = [];
  DATA.blocks.forEach(b => {
    const r = rows[b.id];
    const item = { id: b.id, kind: b.kind, sha: b.sha };
    let any = false;
    if (S.deleted[b.id] && b.kind !== "frontmatter") { item.deleted = true; any = true; }
    if (b.id in S.edited) { item.text = S.edited[b.id]; any = true; }
    if (S.notes[b.id]) { item.note = S.notes[b.id]; any = true; }
    const add = (S.added[b.id] || []).filter(t => t.trim());
    if (add.length) { item.add_after = add; any = true; }
    if (any) out.push(item);
  });
  return out;
}
const payload = () => ({ slug: DATA.slug, file: DATA.file, source_sha: DATA.source_sha, exported: new Date().toISOString(), changes: changed() });

function update() {
  let d=0, e=0, n=0, a=0;
  DATA.blocks.forEach(b => {
    const r = rows[b.id];
    const isD = !!S.deleted[b.id], isE = b.id in S.edited, isN = !!S.notes[b.id], hasA = (S.added[b.id]||[]).length>0;
    r.row.classList.toggle("deleted", isD);
    r.row.classList.toggle("edited", isE && !isD);
    r.row.classList.toggle("noted", isN);
    r.row.classList.toggle("has-add", hasA);
    d += isD; e += isE; n += isN; a += (S.added[b.id]||[]).filter(t=>t.trim()).length;
    const any = isD || isE || isN || hasA;
    r.row.classList.toggle("hidden", $("#onlyChanged").checked && !any);
  });
  $("#counts").innerHTML = `<b>${d}</b> deleted · <b>${e}</b> edited · <b>${n}</b> notes · <b>${a}</b> added`;
  if ($("#jsonbox").style.display === "block") $("#jsonout").value = JSON.stringify(payload(), null, 2);
  save();
}
function toast(msg) { const t=$("#toast"); t.textContent=msg; t.classList.add("show"); clearTimeout(toast.h); toast.h=setTimeout(()=>t.classList.remove("show"), 2200); }

$("#onlyChanged").addEventListener("change", update);
$("#btnShow").onclick = () => { const b=$("#jsonbox"); b.style.display = b.style.display==="block" ? "none" : "block"; update(); };
$("#btnCopy").onclick = async () => {
  const txt = JSON.stringify(payload(), null, 2);
  try { await navigator.clipboard.writeText(txt); toast("JSON copied — paste it to Claude"); }
  catch(e) { $("#jsonbox").style.display="block"; $("#jsonout").value=txt; $("#jsonout").select(); toast("press Ctrl/Cmd+C"); }
};
$("#btnDl").onclick = () => {
  const blob = new Blob([JSON.stringify(payload(), null, 2)], { type:"application/json" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = DATA.slug + "-review.json";
  document.body.append(a); a.click(); a.remove(); toast("saved " + DATA.slug + "-review.json");
};
$("#btnReset").onclick = () => { if (confirm("Discard all review changes on this page?")) { S = {deleted:{},edited:{},notes:{},added:{}}; save(); location.reload(); } };

document.querySelectorAll("textarea").forEach(t => grow(t));
window.addEventListener("load", () => document.querySelectorAll("#blocks textarea").forEach(grow));
window.addEventListener("resize", () => document.querySelectorAll("#blocks textarea").forEach(grow));
update();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
