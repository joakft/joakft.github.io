#!/usr/bin/env python3
"""Apply an exported review (JSON from review.html) back to the draft.

    python3 tools/apply_review.py drafts/<slug>/article.qmd [review.json]

If no JSON path is given, the newest ~/Downloads/<slug>-review*.json is used.
The previous version is kept as article.qmd.bak (numbered if it already exists).
Notes are printed, not applied: they are instructions for Claude to act on.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from draftlib import join_blocks, sha, split_blocks  # noqa: E402


def find_json(slug: str) -> Path:
    cands = sorted(Path.home().glob(f"Downloads/{slug}-review*.json"), key=lambda p: p.stat().st_mtime)
    if not cands:
        sys.exit(f"No ~/Downloads/{slug}-review*.json found; pass the path explicitly.")
    return cands[-1]


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    rj = Path(sys.argv[2]).expanduser() if len(sys.argv) == 3 else find_json(src.parent.name)
    review = json.loads(rj.read_text(encoding="utf-8"))
    text = src.read_text(encoding="utf-8")
    if review.get("source_sha") != sha(text):
        print("WARNING: the draft changed since this review page was built; matching blocks by id+hash.")

    blocks = split_blocks(text)
    by_id = {b["id"]: b for b in blocks}
    deleted = edited = added = skipped = 0
    notes = []
    for ch in review["changes"]:
        b = by_id.get(ch["id"])
        if b is None or sha(b["text"]) != ch["sha"]:
            print(f"  ! skipped {ch['id']}: block no longer matches (rebuild the review page)")
            skipped += 1
            continue
        if ch.get("deleted"):
            b["_delete"] = True
            deleted += 1
        elif "text" in ch:
            b["text"] = ch["text"]
            edited += 1
        if ch.get("add_after"):
            b["_add"] = ch["add_after"]
            added += len(ch["add_after"])
        if ch.get("note"):
            notes.append((ch["id"], ch["note"], b["text"].strip().split("\n")[0][:70]))

    out = []
    for b in blocks:
        if not b.get("_delete"):
            out.append(b)
        for t in b.get("_add", []):
            out.append({"text": t})

    bak = src.with_suffix(src.suffix + ".bak")
    n = 1
    while bak.exists():
        n += 1
        bak = src.with_suffix(src.suffix + f".bak{n}")
    bak.write_text(text, encoding="utf-8")
    src.write_text(join_blocks(out), encoding="utf-8")
    print(f"applied: {deleted} deleted, {edited} edited, {added} added, {skipped} skipped  (backup: {bak.name})")
    if notes:
        print("\nNotes for Claude:")
        for bid, note, head in notes:
            print(f"  [{bid}] {head!r}\n      -> {note}")


if __name__ == "__main__":
    main()
