"""Pieces the pages share: where things are saved, status, notes and small formatting helpers."""

from __future__ import annotations

from datetime import date

import streamlit as st

from . import account
from . import location as L
from . import plants as P
from . import schedule, store
from .layout import Note, depth_ok, sun_ok

PAGES: dict[str, st.Page] = {}

NOTE_ICONS = {
    "good": ":material/thumb_up:",
    "avoid": ":material/do_not_disturb_on:",
    "watch": ":material/bug_report:",
    "lore": ":material/auto_stories:",
    "shade": ":material/wb_cloudy:",
    "space": ":material/open_in_full:",
    "family": ":material/autorenew:",
    "depth": ":material/height:",
    "sun": ":material/light_mode:",
    "zone": ":material/ac_unit:",
    "perennial": ":material/event_repeat:",
}
EVIDENCE_COLORS = {"research": "green", "practical": "blue", "mixed": "orange", "tradition": "gray"}


def place() -> L.Place | None:
    return L.Place.from_dict(store.get_setting("place"))


def plan_year() -> int:
    saved = store.get_setting("plan_year")
    if saved:
        return int(saved)
    pl = place()
    return L.default_plan_year(pl.frost if pl else None)


def anchors() -> dict[str, date] | None:
    pl = place()
    return L.anchors(pl.frost, plan_year()) if pl else None


def nice_date(md: str | None, short: bool = False) -> str:
    """'05/13' -> 'May 13' ('Oct 12' when short)."""
    d = L.month_day(md, 2001)
    if not d:
        return "not known"
    return f"{d:%b} {d.day}" if short else f"{d:%B} {d.day}"


def page_link(name: str, label: str, icon: str | None = None) -> None:
    if name in PAGES:
        st.page_link(PAGES[name], label=label, icon=icon)


def text_and_buttons(key: str, align: str = "center"):
    """A card row: text on the left, buttons on the right. `key` must be unique on the page.

    The button side is as wide as its labels and the text gets the rest, so labels are never cut off
    at the larger text sizes. The text keeps a minimum width (garden/look.py), so on a narrow screen
    the buttons move under the text.
    """
    row = st.container(horizontal=True, wrap=True, vertical_alignment=align, gap="small")
    return row.container(width="stretch", key=f"cardtext_{key}"), row.container(width="content")


def go_to_guide(pid: str) -> None:
    st.session_state["guide_plant"] = pid
    st.switch_page(PAGES["guide"])


def evidence_badge(evidence: str | None) -> str:
    if not evidence:
        return ""
    return f":{EVIDENCE_COLORS.get(evidence, 'gray')}-badge[{P.evidence_label(evidence)}]"


def show_note(note: Note, with_sources: bool = True) -> None:
    icon = NOTE_ICONS.get(note.kind, ":material/info:")
    line = f"{icon} {note.text}"
    badge = evidence_badge(note.evidence)
    if badge:
        line += f" {badge}"
    st.markdown(line)
    if with_sources and note.sources:
        links = ", ".join(f"[{s.get('publisher') or s.get('title')}]({s['url']})" for s in note.sources if s.get("url"))
        if links:
            st.caption(f"Source: {links}")


def legend(family_keys: list[str]) -> None:
    from .bedmap import FAMILY_COLORS

    chips = []
    for key in family_keys:
        bg, fg = FAMILY_COLORS.get(key, ("#E9E4D4", "#3B3A30"))
        chips.append(
            f'<span style="background:{bg};color:{fg};padding:2px 8px;border-radius:6px;font-size:13px;'
            f'white-space:nowrap">{P.family_name(key)}</span>'
        )
    if chips:
        st.html(f'<div style="display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px">{"".join(chips)}</div>')


def fit_checks(pid: str, p: dict) -> list[tuple[bool, str]]:
    """Plain checks of how a plant suits this gardener's place and beds: (ok, text)."""
    out: list[tuple[bool, str]] = []
    pl = place()
    beds = store.list_beds()
    if beds:
        if any(depth_ok(p, b) for b in beds):
            out.append((True, "Your beds are deep enough"))
        else:
            deepest = max(b.depth_in for b in beds)
            out.append((False, f"Needs {p['depth_in']['min']} in of soil; your deepest bed is {deepest} in"))
        if any(sun_ok(p, b) for b in beds):
            out.append((True, "One of your beds gets enough sun"))
        else:
            out.append((False, f"Needs about {p['sun']['min_hours']} hours of sun; your beds get less"))
    a = anchors()
    if a:
        _, warnings = schedule.tasks_for(pid, p, a)
        out.append((False, "Tight for your season: pick a fast variety") if warnings else (True, "Fits your growing season"))
    zone = pl.zone_number if pl else None
    if zone and p.get("hardy_zones") and p["life_cycle"] in ("perennial", "tender_perennial"):
        lo, hi = p["hardy_zones"]
        if zone < lo - 1:
            out.append((False, f"Not winter hardy in zone {zone}: grow it for one season, or bring it indoors"))
        elif zone == lo - 1:
            out.append((False, f"Borderline in zone {zone}: needs a very hardy variety and thick winter mulch"))
        elif zone > hi:
            out.append((False, f"Prefers zones {lo} to {hi}; zone {zone} may be too warm"))
        else:
            out.append((True, f"Comes back each year in zone {zone}"))
    if pid == "onion" and pl and pl.lat is not None:
        out.append((True, f"Buy {L.onion_type(pl.lat)} onions for your area"))
    if pid == "garlic" and zone:
        if zone <= 5:
            out.append((True, "Hardneck garlic suits your cold winters"))
        elif zone >= 8:
            out.append((True, "Softneck garlic suits your mild winters"))
        else:
            out.append((True, "Hardneck and softneck garlic both grow here"))
    return out


def status() -> list[tuple[str, str, bool, str]]:
    """(page name, step label, done, detail) for each planning step."""
    pl = place()
    beds = store.list_beds()
    wishes = store.get_wishlist()
    year = plan_year()
    placed = sum(len(store.get_layout(b.id, year)) for b in beds)
    wanted = sum(wishes.values())
    where_detail = "Not set yet"
    if pl:
        bits = [f"Zone {pl.zone}" if pl.zone else None]
        if pl.frost and pl.frost.last:
            bits.append(f"last frost {nice_date(pl.frost.last)}")
        where_detail = ", ".join(b for b in bits if b) or pl.zip
    return [
        ("where", "Where you garden", bool(pl), where_detail),
        ("beds", "Your beds", bool(beds),
         f"{len(beds)} bed{'s' if len(beds) != 1 else ''}, {sum(b.squares for b in beds)} squares" if beds else "None yet"),
        ("choose", "What to grow", bool(wishes),
         f"{len(wishes)} plants, {wanted} squares" if wishes else "Nothing picked yet"),
        ("layout", "Layout", placed > 0, f"{placed} squares planted" if placed else "Not planned yet"),
        ("calendar", "Planting calendar", bool(pl and placed), f"For {year}" if pl and placed else "After the layout"),
    ]


def sidebar() -> None:
    with st.sidebar:
        st.markdown("### Raised bed garden")
        st.caption("Plan your beds, step by step.")
        for _name, label, done, detail in status():
            icon = ":material/check_circle:" if done else ":material/radio_button_unchecked:"
            st.markdown(f"{icon} **{label}**  \n:gray[{detail}]")
        account.sidebar_account()
