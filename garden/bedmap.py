"""The bed map: a raised bed drawn from above as 1 ft squares that you can tap.

A Streamlit v2 component (no iframe). North is at the top. On a narrow screen a long bed is
turned so north is on the left, which keeps the squares big enough to tap.
"""

from __future__ import annotations

import streamlit as st

from . import plants as P
from .store import Bed, Layout

# Fill and text colors for each plant family (text on fill passes WCAG AA).
FAMILY_COLORS = {
    "nightshade": ("#F4CFC4", "#6E2614"),
    "carrot": ("#FAD9B8", "#6F3510"),
    "squash": ("#F6E6AE", "#5E470A"),
    "daisy": ("#E6EFBF", "#47520F"),
    "legume": ("#CFE5C3", "#2A4D1A"),
    "mint": ("#C6E6DA", "#1C4A3C"),
    "cabbage": ("#CBDDEB", "#1E3D57"),
    "onion": ("#DDD3EE", "#3D2B61"),
    "beet": ("#EFCFE0", "#5E1F42"),
    "rose": ("#EAD9C6", "#5B4026"),
    "nasturtium": ("#FBE7CF", "#6B3F12"),
}
DEFAULT_COLORS = ("#E9E4D4", "#3B3A30")

CSS = """
.bm { font-family: inherit; color: var(--fg, #2b2b24); }
.fit { display: inline-block; max-width: 100%; }
.edge { text-align: center; font-size: 12px; color: var(--muted, #6b6655); margin: 2px 0; letter-spacing: .03em; }
.row { display: flex; align-items: stretch; gap: 4px; }
.side { writing-mode: vertical-rl; transform: rotate(180deg); font-size: 12px; color: var(--muted, #6b6655);
        text-align: center; letter-spacing: .03em; }
.frame { background: #9b7653; padding: 6px; border-radius: 8px; overflow-x: auto; }
.grid { display: grid; gap: 3px; }
.sq { border: 0; border-radius: 4px; padding: 2px; margin: 0; display: flex; flex-direction: column;
      align-items: center; justify-content: center; text-align: center; font: inherit; cursor: pointer;
      line-height: 1.15; overflow: hidden; position: relative; min-width: 0; }
.sq .nm { font-size: 12px; font-weight: 600; max-width: 100%; overflow-wrap: normal; word-break: keep-all; }
.sq .nm.one { white-space: nowrap; }
.sq .ct { font-size: 11px; margin-top: 2px; }
.sq.empty { background: #6e5440; color: #e9dcc7; }
.sq.empty .ct { opacity: .75; }
.sq.sel { box-shadow: inset 0 0 0 3px #1f3b1c, inset 0 0 0 5px #ffffff; }
.sq:focus-visible { outline: 3px solid #1d4ed8; outline-offset: -3px; }
.sq .pl { position: absolute; bottom: 4px; left: 4px; width: 9px; height: 9px; border-radius: 50%;
          background: #2f6b2a; box-shadow: 0 0 0 2px #fff; }
.sq.planned { background: #6e5440 !important; color: #f3e9d8 !important; }
.sq .warn { position: absolute; top: 4px; right: 4px; width: 10px; height: 10px; border-radius: 50%;
            background: #b3261e; box-shadow: 0 0 0 2px #fff; }
"""

JS = r"""
export default function (component) {
  const { data, setTriggerValue, parentElement } = component;
  let root = parentElement.querySelector(".bm");
  if (!root) {
    root = document.createElement("div");
    root.className = "bm";
    parentElement.appendChild(root);
  }
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

  root._draw = () => {
    const d = data || {};
    const cols = d.cols || 1, rows = d.rows || 1;
    const width = root.clientWidth || parentElement.host?.clientWidth || 600;
    const gap = 3, frame = 12, side = 22;
    const fit = (n) => Math.floor((width - frame - side * 2 - gap * (n - 1)) / n);
    let size = fit(cols), turn = false;
    if (size < 56 && rows < cols && fit(rows) > size) { turn = true; size = fit(rows); }
    size = Math.max(44, Math.min(size, d.max_size || 96));
    const dc = turn ? rows : cols, dr = turn ? cols : rows;
    const place = (x, y, w, h) => turn
      ? { c: y, r: cols - x - w, sc: h, sr: w }
      : { c: x, r: y, sc: w, sr: h };

    const covered = new Set();
    let cells = "";
    for (const b of d.blocks || []) {
      for (let i = 0; i < b.w; i++) for (let j = 0; j < b.h; j++) covered.add(`${b.x + i},${b.y + j}`);
      const p = place(b.x, b.y, b.w, b.h);
      const sel = d.selected && d.selected[0] >= b.x && d.selected[0] < b.x + b.w && d.selected[1] >= b.y && d.selected[1] < b.y + b.h;
      cells += `<button class="sq${sel ? " sel" : ""}${b.planned ? " planned" : ""}" data-x="${b.x}" data-y="${b.y}"
        style="grid-column:${p.c + 1} / span ${p.sc};grid-row:${p.r + 1} / span ${p.sr};background:${esc(b.bg)};color:${esc(b.fg)}"
        aria-label="${esc(b.aria)}" title="${esc(b.aria)}">
        <span class="nm${String(b.name).includes(" ") ? "" : " one"}">${esc(b.name)}</span><span class="ct">${esc(b.count)}</span>
        ${b.warn ? '<span class="warn" aria-hidden="true"></span>' : ""}${b.planted ? '<span class="pl" aria-hidden="true"></span>' : ""}</button>`;
    }
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      if (covered.has(`${x},${y}`)) continue;
      const p = place(x, y, 1, 1);
      const sel = d.selected && d.selected[0] === x && d.selected[1] === y;
      const aria = `Row ${y + 1}, square ${x + 1}: empty`;
      cells += `<button class="sq empty${sel ? " sel" : ""}" data-x="${x}" data-y="${y}"
        style="grid-column:${p.c + 1};grid-row:${p.r + 1}" aria-label="${aria}" title="${aria}">
        <span class="ct">${esc(d.empty_label || "")}</span></button>`;
    }
    const grid = `<div class="frame"><div class="grid" role="group" aria-label="${esc(d.label || "Bed")}"
      style="grid-template-columns:repeat(${dc}, ${size}px);grid-template-rows:repeat(${dr}, ${size}px)">${cells}</div></div>`;
    root.innerHTML = turn
      ? `<div class="fit"><div class="row"><div class="side">North</div>${grid}<div class="side">South</div></div></div>`
      : `<div class="fit"><div class="edge">North</div>${grid}<div class="edge">South</div></div>`;
    // Shrink a name until its longest word fits the square.
    root.querySelectorAll(".sq .nm").forEach((el) => {
      let size = 12;
      while (el.scrollWidth > el.clientWidth + 1 && size > 9) { size -= 1; el.style.fontSize = size + "px"; }
    });
    root.querySelectorAll("button.sq").forEach((btn) => {
      btn.addEventListener("click", () => {
        setTriggerValue("tap", { x: Number(btn.dataset.x), y: Number(btn.dataset.y), n: Date.now() });
      });
    });
  };
  root._draw();
  if (!root._observer) {
    root._observer = new ResizeObserver(() => {
      if (root._width !== root.clientWidth) { root._width = root.clientWidth; root._draw(); }
    });
    root._observer.observe(root);
  }
}
"""

_bedmap = st.components.v2.component("garden_bedmap", css=CSS, js=JS)


def colors(p: dict | None) -> tuple[str, str]:
    if not p:
        return DEFAULT_COLORS
    return FAMILY_COLORS.get(p.get("family_key", ""), DEFAULT_COLORS)


def blocks(layout: Layout, catalog: dict, warn: set[tuple[int, int]] | None = None,
           planted: set[tuple[int, int]] | None = None, status: dict | None = None) -> list[dict]:
    """One drawing block per plant (big plants cover several squares).

    planted: squares marked as planted (a small green dot). status: square -> (fill, text, word) for the
    Today map; planned squares with no status are drawn as bare soil.
    """
    warn = warn or set()
    planted = planted or set()
    out = []
    done = set()
    for (x, y), (pid, gid) in sorted(layout.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        key = gid or (x, y)
        if key in done:
            continue
        done.add(key)
        squares = [s for s, c in layout.items() if gid and c[1] == gid] if gid else [(x, y)]
        x0, y0 = min(s[0] for s in squares), min(s[1] for s in squares)
        w = max(s[0] for s in squares) - x0 + 1
        h = max(s[1] for s in squares) - y0 + 1
        p = catalog.get(pid)
        bg, fg = colors(p)
        name = p["short"] if p else pid
        if p:
            count = P.plants_in(p, len(squares)) if gid else str(p["spacing"]["per_square"])
        else:
            count = ""
        aria = f"Row {y0 + 1}, square {x0 + 1}: {p['name'] if p else pid}, {P.plants_in(p, len(squares)) if p else ''}"
        is_planted = any(s in planted for s in squares)
        planned = False
        if status is not None:
            st_ = next((status[s] for s in squares if s in status), None)
            if st_:
                bg, fg, count = st_
                aria += f", {count}"
            else:
                planned, count = True, "planned"
                aria += ", planned, not planted yet"
        elif is_planted:
            aria += ", planted"
        out.append({
            "x": x0, "y": y0, "w": w, "h": h, "name": name, "count": count, "bg": bg, "fg": fg,
            "aria": aria, "warn": any(s in warn for s in squares), "planned": planned,
            "planted": is_planted and status is None,
        })
    return out


def bed_map(bed: Bed, layout: Layout, catalog: dict, *, key: str, selected=None, warn=None, empty_label: str = "",
            planted=None, status=None):
    """Draw the bed. Returns the tapped square as (x, y), or None."""
    result = _bedmap(
        data={
            "cols": bed.cols,
            "rows": bed.rows,
            "blocks": blocks(layout, catalog, warn, planted, status),
            "selected": list(selected) if selected else None,
            "label": f"{bed.name}, {bed.cols} by {bed.rows} feet, north at the top",
            "empty_label": empty_label,
        },
        key=key,
        on_tap_change=lambda: None,
    )
    tap = result.get("tap") if result else None
    if tap and "x" in tap and "y" in tap:
        return int(tap["x"]), int(tap["y"])
    return None
