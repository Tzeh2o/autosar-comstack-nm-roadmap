# AUTOSAR ComStack & Network Management — Learning Roadmap

A detailed, beginner-friendly roadmap for learning the **AUTOSAR Classic Platform
communication stack** (Can, CanIf, PduR, COM, CanTp, LIN/FlexRay/Ethernet, IpduM, SecOC, E2E)
and **network management** (EcuM, BswM, ComM, Nm, CanNm, CanSM, wake-up, partial networking) —
including the basics (SWC, RTE, BSW, MCAL, CDD, methodology, ARXML), and a **senior track**
on vehicle-wide network management (NM concept design, coordinators, timing analysis,
Ethernet/TC10 and system-level partial networking, robustness and validation).

* **25 chapters** in 5 phases (+ glossary and resources)
* **71 schemas** (inline SVG, light & dark mode), all listed in the index
* An interactive NM timing calculator (chapter 23)
* Self-check questions and key takeaways in every chapter
* **4 hands-on labs** in C/Python (`labs/`)
* Progress tracking, chapter filter, dark mode — no server, no build step, works offline

## Open it

Double-click **`index.html`** (or open it in any modern browser).
Everything is static HTML/CSS/JS with relative links, so it also works from a USB stick or
any static web host (GitHub Pages, intranet).

Optional local server (nicer URLs, same result):

```bash
python -m http.server 8000
# then browse to http://localhost:8000
```

## Structure

```
index.html                 roadmap, module map, contents, list of schemas
assets/css/style.css       design system (light/dark), diagram styles
assets/js/main.js          navigation (single source of truth), progress, theme, highlighting
docs/01-foundations/       01–05  C & CAN, architecture, SWC/RTE, BSW/MCAL/CDD, methodology
docs/02-comstack/          06–12  overview, Can/CanIf/CanTrcv, PduR, COM, CanTp, LIN/FR/ETH, advanced
docs/03-network-management 13–17  NM concepts, ComM, CanNm & Nm, CanSM/bus-off/wake-up, partial networking
docs/04-practice/          18–20  configuration workflow, debugging & testing, labs & interview prep
docs/05-senior-nm/         21–25  NM architecture, coordinator, timing analysis, Ethernet & PN, robustness & validation
docs/appendix/             glossary, resources & specifications
labs/                      lab01 signal packing · lab02 CanTp · lab03 CanNm simulator · lab04 NM monitor
tools/build_contents.py    regenerates the contents/schema lists in index.html
```

## Adding or editing a chapter

1. Copy an existing chapter page as a template (keep `data-root` and `data-page` on `<body>`).
2. Add the chapter to the `NAV` array at the top of `assets/js/main.js` (sidebar, pager, progress).
3. Give every schema a `<figure class="figure" id="fig-N-M">` with `<figcaption><b>Figure N.M — Title.</b> …`.
4. Run `python tools/build_contents.py` to refresh the index contents and list of schemas.
   Run it again before every publish: it also stamps a version (`?v=…`) on the shared CSS/JS
   references in every page, so visitors' browsers load the new navigation instead of a cached one.

## Disclaimer

Educational material. AUTOSAR® is a registered trademark of the AUTOSAR development partnership.
Module behaviour and API names vary between releases (4.x, R19-11+) and vendor implementations —
always confirm against the SWS documents of your release.
