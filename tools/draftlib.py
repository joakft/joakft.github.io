"""Shared helpers for the local draft-review workflow.

A draft is a Quarto markdown file (drafts/<slug>/article.qmd). It is split into
"blocks" — frontmatter, headings, paragraphs, lists, images, code fences, fenced
divs, tables — so that each block can be reviewed (deleted / edited / commented)
independently, and so that the same split is reproducible when applying the
review back to the file.
"""
import hashlib
import re


def sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def classify(text: str) -> str:
    first = text.lstrip().split("\n", 1)[0]
    if re.match(r"#{1,6}\s", first):
        return "heading"
    if first.startswith("!["):
        return "image"
    if first.startswith("```"):
        return "code"
    if first.startswith(":::"):
        return "div"
    if first.startswith("|"):
        return "table"
    if re.match(r"([-*+]|\d+[.)])\s", first):
        return "list"
    return "para"


def split_blocks(text: str):
    """Return a list of {"id", "kind", "text"} dicts. Frontmatter has id 'fm'."""
    lines = text.replace("\r\n", "\n").split("\n")
    blocks = []
    i = 0
    if lines and lines[0].strip() == "---":
        j = 1
        while j < len(lines) and lines[j].strip() != "---":
            j += 1
        blocks.append(("frontmatter", "\n".join(lines[: j + 1])))
        i = j + 1

    cur = []
    fence = None
    depth = 0

    def flush():
        if cur:
            t = "\n".join(cur)
            blocks.append((classify(t), t))
            cur.clear()

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if fence:
            cur.append(ln)
            if s.startswith(fence) and len(cur) > 1:
                fence = None
                flush()
        elif depth > 0:
            cur.append(ln)
            if s.startswith(":::"):
                depth += -1 if s == ":::" else 1
            if depth == 0:
                flush()
        elif s == "":
            flush()
        else:
            if not cur and s.startswith("```"):
                fence = re.match(r"`+", s).group(0)
            elif not cur and s.startswith(":::") and s != ":::":
                depth = 1
            cur.append(ln)
        i += 1
    flush()

    out = []
    n = 0
    for kind, t in blocks:
        if kind == "frontmatter":
            bid = "fm"
        else:
            n += 1
            bid = f"b{n:03d}"
        out.append({"id": bid, "kind": kind, "text": t})
    return out


def join_blocks(blocks) -> str:
    return "\n\n".join(b["text"].strip("\n") for b in blocks) + "\n"
