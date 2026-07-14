"""Tiny markdown-lite renderer for lesson bodies (headers, bold/italic,
tables, blockquotes, lists, paragraphs). Deliberately minimal — swap for
`markdown-it` when lesson content grows richer."""
import html
import re


def render(text: str) -> str:
    out, table, in_ul = [], [], False

    def flush_table():
        nonlocal table
        if not table:
            return
        head, *rows = table
        cells = lambda r: [c.strip() for c in r.strip("|").split("|")]
        h = "".join(f"<th>{html.escape(c)}</th>" for c in cells(head))
        body = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>"
                                        for c in cells(r)) + "</tr>"
                       for r in rows if not re.match(r"^[\s|:-]+$", r))
        out.append(f"<table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table>")
        table = []

    def close_ul():
        nonlocal in_ul
        if in_ul:
            out.append("</ul>")
            in_ul = False

    def inline(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
        s = re.sub(r"« (.+?) »", r"<span class='qc'>« \1 »</span>", s)
        return s

    for line in (text or "").splitlines():
        if line.strip().startswith("|"):
            close_ul()
            table.append(line)
            continue
        flush_table()
        s = line.rstrip()
        if not s:
            close_ul()
            continue
        if s.startswith("### "):
            close_ul(); out.append(f"<h3>{inline(s[4:])}</h3>")
        elif s.startswith("## "):
            close_ul(); out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("> "):
            close_ul(); out.append(f"<blockquote>{inline(s[2:])}</blockquote>")
        elif s.lstrip().startswith(("- ", "• ")):
            if not in_ul:
                out.append("<ul>"); in_ul = True
            out.append(f"<li>{inline(s.lstrip()[2:])}</li>")
        else:
            close_ul(); out.append(f"<p>{inline(s)}</p>")
    flush_table(); close_ul()
    return "\n".join(out)
