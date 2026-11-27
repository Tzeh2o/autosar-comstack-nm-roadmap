"""Regenerate the "Contents" and "List of schemas" sections of index.html,
and stamp a cache-busting version on the shared CSS/JS in every page.

Run from the repository root after adding or editing chapters (and before publishing):
    python tools/build_contents.py

It scans docs/<phase>/*.html for the <h1>, <meta description>, <h2 id> headings
and <figure id="fig-..."> captions, then rewrites the blocks between the
<!--CONTENTS:BEGIN/END--> and <!--FIGURES:BEGIN/END--> markers in index.html.
It also rewrites every reference to assets/css/style.css and assets/js/main.js
as "...?v=<hash of their content>", so browsers fetch new copies after a change
instead of combining new pages with an old cached navigation script.
Standard library only.
"""
import hashlib
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PHASES = [
    ("01-foundations", "1", "ph1", "Foundations", "C, CAN, AUTOSAR architecture, SWC/RTE, BSW, CDD and methodology", "Weeks 1–3"),
    ("02-comstack", "2", "ph2", "Communication Stack", "Can, CanIf, PduR, COM, CanTp, LIN/FlexRay/Ethernet and advanced modules", "Weeks 4–9"),
    ("03-network-management", "3", "ph3", "Network Management", "EcuM, BswM, ComM, Nm, CanNm, CanSM, wake-up and partial networking", "Weeks 10–13"),
    ("04-practice", "4", "ph4", "Practice", "Configuration workflow, debugging, labs, projects and interview prep", "Weeks 14–16"),
    ("05-senior-nm", "5", "ph6", "Senior Network Management", "NM architecture and concept design, coordinators, timing analysis, Ethernet/TC10 and system-level PN, robustness and validation", "Weeks 17–22"),
    ("appendix", "A", "ph5", "Appendix", "Glossary, specifications, standards, books and tools", "Reference"),
]
SKIP_SECTIONS = {"quiz"}

TAG = re.compile(r"<[^>]+>")


def text(html: str) -> str:
    return re.sub(r"\s+", " ", TAG.sub("", html)).strip()


def parse(path: pathlib.Path) -> dict:
    src = path.read_text(encoding="utf-8")
    h1 = text(re.search(r"<h1[^>]*>(.*?)</h1>", src, re.S).group(1))
    desc_m = re.search(r'<meta name="description" content="([^"]*)"', src)
    page_m = re.search(r'data-page="([^"]+)"', src)
    sections = [(m.group(1), text(m.group(2)))
                for m in re.finditer(r'<h2 id="([^"]+)"[^>]*>(.*?)</h2>', src, re.S)
                if m.group(1) not in SKIP_SECTIONS]
    figures = []
    for m in re.finditer(r'<figure class="figure[^"]*" id="(fig-[^"]+)">.*?<figcaption><b>(.*?)</b>', src, re.S):
        cap = text(m.group(2))
        num_m = re.match(r"Figure\s+([\d.]+)\s*[—-]\s*(.*?)\.?$", cap)
        num, title = (num_m.group(1), num_m.group(2)) if num_m else ("?", cap)
        figures.append((m.group(1), num, title))
    return {"h1": h1, "desc": desc_m.group(1) if desc_m else "", "page": page_m.group(1) if page_m else "",
            "sections": sections, "figures": figures}


def build():
    contents, fig_rows = [], []
    index_src = (ROOT / "index.html").read_text(encoding="utf-8")
    for fid, num, title in parse(ROOT / "index.html")["figures"]:
        fig_rows.append(f'<tr><td>{num}</td><td><a href="#{fid}">{title}</a></td><td><a href="#roadmap">Overview</a></td></tr>')

    for folder, num, cls, name, desc, weeks in PHASES:
        files = sorted((ROOT / "docs" / folder).glob("*.html"))
        chapters = [(f, parse(f)) for f in files]
        n_figs = sum(len(c["figures"]) for _, c in chapters)
        meta = f"{weeks} · {len(chapters)} {'chapters' if num.isdigit() else 'pages'}" + (f" · {n_figs} diagrams" if n_figs else "")
        out = [f'<div class="phase-block" id="phase-{num.lower()}">',
               f'  <div class="phase-head"><span class="ph-num {cls}">{num}</span><div><h3>{"Phase " + num + " · " if num.isdigit() else ""}{name}</h3><p>{desc}</p></div><span class="ph-meta">{meta}</span></div>',
               '  <ol class="toc-chapters">']
        for f, c in chapters:
            rel = f.relative_to(ROOT).as_posix()
            chips = [f'<a href="{rel}#{sid}">{stitle}</a>' for sid, stitle in c["sections"]]
            chips += [f'<a class="fig" href="{rel}#{fid}">Fig {fnum}</a>' for fid, fnum, _ in c["figures"]]
            label = "Sections and diagrams" if c["figures"] else "Sections"
            out.append(f'    <li><span class="cn">{c["page"]}</span><div class="cmain"><a class="ct" href="{rel}">{c["h1"]}</a>'
                       f'<span class="done-mark" data-done-for="{c["page"]}" style="display:none">✓ completed</span>'
                       f'<span class="cd">{c["desc"]}</span>'
                       f'<details><summary>{label}</summary><span class="cs">{"".join(chips)}</span></details></div></li>')
            for fid, fnum, ftitle in c["figures"]:
                fig_rows.append(f'<tr><td>{fnum}</td><td><a href="{rel}#{fid}">{ftitle}</a></td>'
                                f'<td><a href="{rel}">{c["page"]} · {c["h1"]}</a></td></tr>')
        out += ["  </ol>", "</div>"]
        contents.append("\n".join(out))

    figures = (f'<details class="more-block"><summary>Show all {len(fig_rows)} diagrams</summary>\n'
               '<div class="table-wrap"><table class="fig-table"><thead><tr><th>Fig.</th><th>Diagram</th><th>Chapter</th></tr></thead><tbody>\n'
               + "\n".join(fig_rows) + "\n</tbody></table></div>\n</details>")
    new = re.sub(r"<!--CONTENTS:BEGIN-->.*?<!--CONTENTS:END-->",
                 lambda _: "<!--CONTENTS:BEGIN-->\n" + "\n".join(contents) + "\n<!--CONTENTS:END-->", index_src, flags=re.S)
    new = re.sub(r"<!--FIGURES:BEGIN-->.*?<!--FIGURES:END-->",
                 lambda _: "<!--FIGURES:BEGIN-->\n" + figures + "\n<!--FIGURES:END-->", new, flags=re.S)
    (ROOT / "index.html").write_text(new, encoding="utf-8")
    print(f"index.html updated: {len(fig_rows)} schemas listed")


def stamp_assets():
    assets = ["assets/css/style.css", "assets/js/main.js"]
    digest = hashlib.sha256(b"".join((ROOT / a).read_bytes() for a in assets)).hexdigest()[:10]
    pattern = re.compile(r'(assets/(?:css/style\.css|js/main\.js))(\?v=[0-9a-f]+)?"')
    pages = [ROOT / "index.html"] + sorted((ROOT / "docs").rglob("*.html"))
    changed = 0
    for page in pages:
        src = page.read_text(encoding="utf-8")
        new = pattern.sub(lambda m: f'{m.group(1)}?v={digest}"', src)
        if new != src:
            page.write_text(new, encoding="utf-8")
            changed += 1
    print(f"asset version {digest} stamped in {changed} of {len(pages)} pages")


if __name__ == "__main__":
    build()
    stamp_assets()
