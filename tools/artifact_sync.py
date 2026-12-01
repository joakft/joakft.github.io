#!/usr/bin/env python3
"""Sync a local draft with the Claude review artifact.

    build  <article.qmd>                       -> drafts/<slug>/artifact.html (page to publish)
    seed   <article.qmd> <out_dir> <round>     -> JSON docs + write lists to load into the artifact DB
    apply  <article.qmd> <docs_dir>            -> apply the reviewed blocks back to article.qmd

The artifact stores one document per block in collection r<round> (fields: order,
kind, text, and the reviewer's deleted / edit / note / after) plus meta/article.
"""
import base64
import json
import mimetypes
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from draftlib import join_blocks, sha, split_blocks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).parent / "review_artifact.html"


def image_map(blocks):
    out = {}
    for b in blocks:
        if b["kind"] != "image":
            continue
        m = re.match(r"!\[[^\]]*\]\(([^)\s]+)", b["text"].strip())
        if not m:
            continue
        rel = m.group(1)
        name = rel.split("/")[-1]
        while rel.startswith("../"):
            rel = rel[3:]
        p = ROOT / rel
        if p.exists():
            mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            out[name] = f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
    return out


def cmd_build(src: Path):
    blocks = split_blocks(src.read_text(encoding="utf-8"))
    html = TEMPLATE.read_text(encoding="utf-8").replace("__IMAGES__", json.dumps(image_map(blocks)))
    out = src.parent / "artifact.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({len(html)//1024} KB)")


def cmd_seed(src: Path, out_dir: Path, rnd: int):
    text = src.read_text(encoding="utf-8")
    blocks = split_blocks(text)
    docs_dir = out_dir / f"r{rnd}"
    docs_dir.mkdir(parents=True, exist_ok=True)
    writes = []
    for i, b in enumerate(blocks):
        p = docs_dir / f"{b['id']}.json"
        p.write_text(json.dumps({"order": i, "kind": b["kind"], "text": b["text"], "sha": sha(b["text"])}, ensure_ascii=False))
        writes.append({"op": "set", "collection": f"r{rnd}", "doc_id": b["id"], "file_path": str(p)})
    for n in range(0, len(writes), 50):
        (out_dir / f"writes_r{rnd}_{n // 50 + 1}.json").write_text(json.dumps(writes[n:n + 50]))
    title = ""
    m = re.search(r'^title:\s*"?(.*?)"?\s*$', blocks[0]["text"], re.M) if blocks and blocks[0]["id"] == "fm" else None
    if m:
        title = m.group(1)
    meta = {"title": title, "file": str(src.relative_to(ROOT)), "collection": f"r{rnd}", "round": rnd,
            "status": "review", "sourceSha": sha(text), "seededAt": int(time.time() * 1000)}
    (out_dir / f"meta_r{rnd}.json").write_text(json.dumps(meta, ensure_ascii=False))
    print(f"{len(blocks)} block docs in {docs_dir}; meta -> {out_dir / f'meta_r{rnd}.json'}")


def load_docs(docs_dir: Path):
    docs = {}
    for p in sorted(docs_dir.glob("*.json")):
        raw = json.loads(p.read_text(encoding="utf-8"))
        d = raw.get("data", raw) if isinstance(raw, dict) else raw
        docs[p.stem] = d
    return docs


def cmd_apply(src: Path, docs_dir: Path):
    text = src.read_text(encoding="utf-8")
    blocks = split_blocks(text)
    docs = load_docs(docs_dir)
    deleted = edited = added = skipped = 0
    notes = []
    out = []
    for b in blocks:
        d = docs.get(b["id"])
        if d is None:
            print(f"  ! no review doc for {b['id']}; kept as is")
            out.append(b)
            continue
        if d.get("sha") and d["sha"] != sha(b["text"]):
            print(f"  ! skipped {b['id']}: draft changed since this round was loaded")
            skipped += 1
            out.append(b)
            continue
        if d.get("note"):
            notes.append((b["id"], d["note"], b["text"].strip().split("\n")[0][:70]))
        if d.get("deleted") and b["id"] != "fm":
            deleted += 1
        else:
            if d.get("edit") is not None and d["edit"] != b["text"]:
                b = dict(b, text=d["edit"])
                edited += 1
            out.append(b)
        for t in d.get("after") or []:
            if isinstance(t, str) and t.strip():
                out.append({"text": t.strip()})
                added += 1
    bak = src.with_suffix(src.suffix + ".bak")
    n = 1
    while bak.exists():
        n += 1
        bak = src.with_suffix(src.suffix + f".bak{n}")
    bak.write_text(text, encoding="utf-8")
    src.write_text(join_blocks(out), encoding="utf-8")
    print(f"applied: {deleted} deleted, {edited} edited, {added} added, {skipped} skipped (backup: {bak.name})")
    if notes:
        print("\nNotes for Claude:")
        for bid, note, head in notes:
            print(f"  [{bid}] {head!r}\n      -> {note}")


def main():
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "build":
        cmd_build(Path(a[1]).resolve())
    elif len(a) == 4 and a[0] == "seed":
        cmd_seed(Path(a[1]).resolve(), Path(a[2]).resolve(), int(a[3]))
    elif len(a) == 3 and a[0] == "apply":
        cmd_apply(Path(a[1]).resolve(), Path(a[2]).resolve())
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
