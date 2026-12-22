import streamlit as st

from garden import plants as P
from garden import schedule as SC
from garden import ui
from garden.layout import lname, note_kind

st.title("Plant guide")

catalog = P.catalog()
ids = list(catalog)
if not ids:
    st.warning("No plant files found in data/plants.")
    st.stop()

wanted = st.session_state.pop("guide_plant", None)
if wanted in ids:
    st.session_state["guide_choice"] = wanted
pid = st.selectbox("Plant", ids, format_func=lambda i: catalog[i]["name"], key="guide_choice")
p = catalog[pid]

level = p["beginner"]["level"]
color = {"easy": "green", "moderate": "orange", "challenging": "red"}[level]
st.header(p["name"])
st.markdown(
    f":{color}-badge[{P.LEVEL_WORDS[level]}] :gray-badge[{P.KIND_WORDS[p['kind']]}] "
    f":gray-badge[{P.SEASON_WORDS[p['season']]}] :gray-badge[{P.FROST_WORDS[p['frost']]}]"
)
st.write(p["summary"])
st.caption(f"{P.family_label(p['family_key'])}. {p['beginner']['note']}")

# What it needs -------------------------------------------------------------------------------
st.subheader("What it needs")
c1, c2 = st.columns(2)
with c1:
    st.markdown(f":material/light_mode: **Sun.** {P.sun_text(p)}." + (f" {p['sun']['note']}" if p["sun"].get("note") else ""))
    st.markdown(f":material/water_drop: **Water.** {p['water']['note']}")
    st.markdown(f":material/compost: **Feeding.** " + " ".join(
        f"{'At planting' if s['stage'] == 'planting' else next((x['name'] for x in p['stages'] if x['key'] == s['stage']), s['stage'])}: {s['what']}"
        for s in p["feeding"]["steps"]))
with c2:
    st.markdown(f":material/grid_view: **Space.** {P.spacing_text(p)}" + (f" {p['spacing']['note']}" if p["spacing"].get("note") else ""))
    st.markdown(f":material/height: **Soil depth.** At least {p['depth_in']['min']} in, best {p['depth_in']['best']} in.")
    lo, hi = p["size"]["height_in"]
    st.markdown(f":material/straighten: **Size.** {lo} to {hi} in tall." + (f" {p['size']['trellis']}" if p["size"].get("trellis") else ""))
    if p.get("hardy_zones"):
        z0, z1 = p["hardy_zones"]
        st.markdown(f":material/ac_unit: **Winter.** Comes back each year in zones {z0} to {z1}.")

# When to plant -------------------------------------------------------------------------------
st.subheader("When to plant where you live")
anchors = ui.anchors()
if anchors:
    tasks, warnings = SC.tasks_for(pid, p, anchors)
    for t in sorted(tasks, key=lambda t: t.start):
        st.markdown(f"**{SC.date_range(t.start, t.end)}**: {t.title}")
        if t.note:
            st.caption(t.note)
    for w in warnings:
        st.warning(w, icon=":material/schedule:")
else:
    st.write("Add your ZIP code on the Where you garden page to see dates for your area.")
if p["planting"].get("note"):
    st.info(p["planting"]["note"], icon=":material/lightbulb:")

# Through the season ----------------------------------------------------------------------------
st.subheader("Through the season")
counted = {"transplant": "planting out", "sowing": "sowing", "planting": "planting"}[p["days_to_harvest"]["from"]]
d0, d1 = p["days_to_harvest"]["days"]
st.caption(f"Days are counted from {counted}. Harvest usually starts {d0} to {d1} days after {counted}.")
for stage in p["stages"]:
    with st.container(border=True):
        st.markdown(f"**{stage['name']}** :gray[from about day {stage['day']}]")
        st.write(stage["what_happens"])
        if stage.get("care"):
            st.markdown("Care: " + " ".join(f"{c.rstrip('.')}." for c in stage["care"]))
        if stage.get("watch_for"):
            st.markdown(":orange[Watch for:] " + " ".join(f"{w.rstrip('.')}." for w in stage["watch_for"]))

# Problems ------------------------------------------------------------------------------------
st.subheader("Common problems")
TYPE_WORDS = {"pest": "Pest", "disease": "Disease", "disorder": "Growing problem"}
org = P.organic()
options = org.get("options", {})
used: list[str] = []
for pr in p["problems"]:
    with st.expander(f"{pr['name']} ({TYPE_WORDS[pr['type']].lower()})"):
        st.markdown(f"**What to look for.** {pr['look_for']}")
        st.markdown(f"**What to do first.** {pr['gentle_fix']}")
        keys = [k for k in pr.get("organic", []) if k in options]
        if keys:
            st.markdown("**If that's not enough,** an organic option:" if len(keys) == 1 else "**If that's not enough,** organic options:")
            for k in keys:
                opt = options[k]
                st.markdown(f"- **{opt['name']}.** {opt['how']}")
                st.caption(opt["caution"])
                used += [k] if k not in used else []
            st.caption("Read **Using sprays safely** below before you spray.")
if used:
    with st.expander("Using sprays safely", icon=":material/health_and_safety:"):
        for line in org.get("safety", []):
            st.markdown(f"- {line}")
        srcs = list(org.get("safety_sources", []))
        for k in used:
            srcs += options[k].get("sources", [])
        seen, links = set(), []
        for src in srcs:
            if src.get("url") and src["url"] not in seen:
                seen.add(src["url"])
                links.append(f"[{src.get('publisher') or src.get('title')}]({src['url']})")
        if links:
            st.caption("Sources: " + ", ".join(links))
st.caption(
    "Start with the hands-on fixes. Organic sprays come second, and only for the problems they help. If a "
    "problem keeps spreading, your local extension office can help you identify it and choose what to do."
)

# Harvest -------------------------------------------------------------------------------------
st.subheader("Harvest")
h = p["harvest"]
st.markdown("**It's ready when:** " + " ".join(f"{s.rstrip('.')}." for s in h["signs"]))
st.markdown(f"**How to pick.** {h['how']}")
st.markdown(f"**How often.** {h['often']}")
st.markdown(f"**Keeping it.** {h['keep']}")

# Neighbors -----------------------------------------------------------------------------------
pairs = P.pairs_for(pid)
st.subheader("Neighbors")
if pairs:
    GROUPS = {
        "good": ("Good neighbors", "Plant these near it."),
        "avoid": ("Keep apart", "Give these some distance."),
        "watch": ("Share pests or diseases", "Fine side by side, but check both often, and give them a new spot next year."),
        "lore": ("Garden lore, not proven", "Common in companion planting charts, with little or no evidence behind them."),
    }
    for kind, (title, hint) in GROUPS.items():
        group = [(o, pr) for o, pr in pairs if note_kind(pr) == kind and o in catalog]
        if not group:
            continue
        st.markdown(f"##### {title}")
        st.caption(hint)
        for other, pr in group:
            st.markdown(f"**{catalog[other]['name']}.** {pr['reason']} {ui.evidence_badge(pr.get('evidence'))}")
            links = ", ".join(f"[{s.get('publisher') or s.get('title')}]({s['url']})" for s in pr.get("sources", []) if s.get("url"))
            if links:
                st.caption(f"Source: {links}")
    with st.expander("What the evidence labels mean"):
        st.markdown(
            f"- {ui.evidence_badge('research')} Trials or studies found the effect.\n"
            f"- {ui.evidence_badge('practical')} A plain physical reason, like shade, space or timing.\n"
            f"- {ui.evidence_badge('mixed')} Some studies found an effect and others didn't.\n"
            f"- {ui.evidence_badge('tradition')} Common in companion planting charts, with little or no evidence."
        )
else:
    st.write("Neighbor notes for this plant aren't ready yet.")

if p.get("tips"):
    st.subheader("Tips")
    for tip in p["tips"]:
        st.markdown(f"- {tip}")

st.subheader("Sources")
for s in p["sources"]:
    st.markdown(f"- [{s['title']}]({s['url']}), {s['publisher']}")
st.caption(f"Written in plain words from these sources. Growing times vary with the variety and the weather; "
           f"seed packets for your {lname(p)} variety give its own days to harvest.")
