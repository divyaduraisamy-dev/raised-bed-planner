"""The app's look, matching the MACSC Recipe Finder: cream and black, big readable text, pill buttons.

The light colors and the fonts (Rubik for text, Londrina Solid for headings) are in
.streamlit/config.toml; the font files are in static/fonts with their licenses. Dark colors are
painted over Streamlit's light theme here, the same way the Recipe Finder does it.

A strip at the top of every page sets the text size (A, A+, A++) and swaps light and dark. The
choice is saved with the garden: on this computer, or with the signed-in account online.
"""

from __future__ import annotations

import streamlit as st

from . import account, store

PALETTES = {
    "light": {"bg": "#F2EAD3", "fg": "#000000", "soft": "#E6DBBC", "line": "rgba(0, 0, 0, 0.45)",
              "muted": "rgba(0, 0, 0, 0.72)", "warn": "#8A3B12", "veil": "rgba(0, 0, 0, 0.3)"},
    "dark": {"bg": "#000000", "fg": "#F2EAD3", "soft": "#1A1A1A", "line": "rgba(242, 234, 211, 0.5)",
             "muted": "rgba(242, 234, 211, 0.8)", "warn": "#F4B183", "veil": "rgba(0, 0, 0, 0.7)"},
}
TEXT_SIZES = {"normal": 18, "large": 21, "xlarge": 25}  # px for 1rem
# Streamlit's :gray[...] and :orange[...] words; these must match grayTextColor and orangeTextColor in
# .streamlit/config.toml, so dark mode can find and repaint them.
GRAY_TEXT = "#4A463C"
ORANGE_TEXT = "#8A3B12"
SIZE_WORDS = {"normal": "A", "large": "A+", "xlarge": "A++"}
DEFAULT = {"mode": "light", "size": "normal"}


def start() -> None:
    """Draw the page's look and the settings strip. Call once, right after set_page_config."""
    _load_saved()
    st.html(page_css(st.session_state.look_mode, st.session_state.look_size))
    settings_strip()


def _load_saved() -> None:
    """Once per visit, pick up the choice saved with this garden (if we know whose garden it is)."""
    if st.session_state.get("look_loaded"):
        return
    st.session_state.setdefault("look_mode", DEFAULT["mode"])
    st.session_state.setdefault("look_size", DEFAULT["size"])
    if not account.has_garden():  # the sign-in page: use this visit's choice only
        return
    saved = store.get_setting("look")
    if isinstance(saved, dict):
        if saved.get("mode") in PALETTES:
            st.session_state.look_mode = saved["mode"]
        if saved.get("size") in TEXT_SIZES:
            st.session_state.look_size = saved["size"]
    st.session_state.look_loaded = True


def _save() -> None:
    if account.has_garden():
        store.set_setting("look", {"mode": st.session_state.look_mode, "size": st.session_state.look_size})


def _flip_colors() -> None:
    st.session_state.look_mode = "dark" if st.session_state.look_mode == "light" else "light"
    _save()


def settings_strip() -> None:
    strip = st.container(horizontal=True, wrap=True, gap="medium", vertical_alignment="bottom", key="look_settings")
    strip.segmented_control("Text size", list(TEXT_SIZES), key="look_size", required=True,
                            format_func=SIZE_WORDS.get, width="content", on_change=_save)
    invert = strip.container(gap="xsmall", width="content", key="invert_box")
    invert.html("<p class='invert-label'>Adjust website color</p>")
    invert.button("Adjust website color", key="invert", on_click=_flip_colors)


def _rgb(hex_color: str) -> str:
    """'#8A3B12' -> 'rgb(138, 59, 18)', the way the browser writes a color into a style attribute."""
    h = hex_color.lstrip("#")
    return f"rgb({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)})"


def page_css(mode: str, size: str) -> str:
    """The page's styling for a color mode ("light"/"dark") and text size."""
    colors = PALETTES[mode]
    variables = "".join(f"--{name}: {value};" for name, value in colors.items())
    return f"""
<style>
    :root {{ {variables} }}
    html {{ font-size: {TEXT_SIZES[size]}px !important; }}

    /* Colors (light is Streamlit's own theme; dark is painted over it) */
    .stApp, [data-testid="stHeader"], [data-testid="stBottomBlockContainer"], [data-testid="stDialog"] [role="dialog"],
    [data-testid="stDialog"] div:has(> [role="dialog"]) {{
        background: var(--bg) !important; color: var(--fg) !important;
    }}
    /* The shade behind a confirmation box, and an outline so the box stands out in dark mode */
    [data-testid="stDialog"] {{ background: var(--veil) !important; }}
    [data-testid="stDialog"] div:has(> [role="dialog"]) {{ border: 2px solid var(--line); }}
    .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp p, .stApp li, .stApp label, .stApp span,
    [data-testid="stDialog"] [role="dialog"] p, [data-testid="stDialog"] [role="dialog"] span,
    [data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"] {{ color: var(--fg); }}
    [data-testid="stCaptionContainer"] {{ opacity: 1 !important; }}
    [data-testid="stCaptionContainer"] p, [data-testid="stCaptionContainer"] span {{ color: var(--muted) !important; }}
    [data-testid="stMarkdownContainer"] a, [data-testid="stCaptionContainer"] a, [data-testid="stDialog"] [role="dialog"] p a {{
        color: var(--fg) !important; text-decoration: underline; text-underline-offset: 0.15em;
    }}
    [data-testid="stPageLink-NavLink"] {{ border-radius: 999px; }}
    [data-testid="stPageLink-NavLink"] * {{ color: var(--fg) !important; }}
    [data-testid="stPageLink-NavLink"]:hover {{ background: var(--soft) !important; }}

    /* Side panel */
    [data-testid="stSidebar"] {{ background: var(--soft) !important; }}
    [data-testid="stSidebar"] * {{ color: var(--fg); }}
    [data-testid="stSidebarNavLink"] {{ border-radius: 1.4rem; height: auto !important; min-height: 2.2rem; }}
    [data-testid="stSidebarNavLink"] span {{ font-size: 1rem; color: var(--fg) !important; }}
    /* Long page names wrap instead of being cut off at the larger text sizes */
    [data-testid="stSidebarNavLink"] span, [data-testid="stSidebarNavLink"] p, [data-testid="stNavSectionHeader"] * {{
        white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
    }}
    [data-testid="stSidebarNavLink"]:hover {{ background: var(--line) !important; }}
    [data-testid="stSidebarNavLink"][aria-current="page"] {{ background: var(--fg) !important; }}
    [data-testid="stSidebarNavLink"][aria-current="page"] * {{ color: var(--soft) !important; }}
    [data-testid="stNavSectionHeader"], [data-testid="stNavSectionHeader"] * {{
        font-size: 0.8rem !important; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase;
        color: var(--muted) !important;
    }}
    [data-testid="stSidebarCollapseButton"] *, [data-testid="stExpandSidebarButton"] * {{ color: var(--fg) !important; }}

    /* Big, readable text */
    .stApp p, .stApp li, .stApp label, .stApp input {{ font-size: 1rem; line-height: 1.55; }}
    .stApp h1 {{ font-size: 2.3rem; line-height: 1.15; padding-bottom: 0.2rem; }}
    .stApp h2 {{ font-size: 1.75rem; }}
    .stApp h3 {{ font-size: 1.35rem; }}
    .stApp h4 {{ font-size: 1.2rem; }}
    [data-testid="stWidgetLabel"] p {{ font-size: 1.05rem !important; font-weight: 600; }}
    /* A check box or switch label is the choice itself, so it stays plain like other choices */
    [data-testid="stCheckbox"] [data-testid="stWidgetLabel"] p {{ font-weight: 400; }}
    /* Labels wrap instead of being cut off with "..." at the larger text sizes */
    [data-testid="stWidgetLabel"] div, [data-testid="stWidgetLabel"] .stMarkdownEllipsis p,
    [data-testid="stMetricLabel"] div, [data-testid="stMetricLabel"] p {{
        white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
    }}
    /* Big numbers (zone, frost dates) in the narrow heading font; they wrap rather than being cut off */
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{
        white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
    }}
    [data-testid="stMetricValue"] p {{
        font-family: 'Londrina Solid', sans-serif; font-size: 2.1rem !important; line-height: 1.1;
    }}

    /* Buttons: big pills, outlined; the main action is filled. Long labels wrap onto a second line
       instead of being cut off, like the Recipe Finder's side panel buttons */
    .stButton > button *, .stFormSubmitButton > button *, .stDownloadButton > button * {{
        white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
        text-align: center;
    }}
    .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{
        height: auto; min-height: 2.8rem; padding: 0.5rem 1.3rem; border-radius: 999px;
        border: 2px solid var(--fg); background: transparent; color: var(--fg);
    }}
    .stButton > button p, .stFormSubmitButton > button p, .stDownloadButton > button p {{ font-size: 1rem; font-weight: 600; }}
    .stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {{
        background: var(--soft); color: var(--fg); border-color: var(--fg);
    }}
    .stApp button[data-testid="stBaseButton-primary"], .stApp button[data-testid="stBaseButton-primaryFormSubmit"],
    [data-testid="stDialog"] [role="dialog"] button[data-testid="stBaseButton-primary"] {{ background: var(--fg); color: var(--bg); }}
    .stApp button[data-testid="stBaseButton-primary"] *, .stApp button[data-testid="stBaseButton-primaryFormSubmit"] *,
    [data-testid="stDialog"] [role="dialog"] button[data-testid="stBaseButton-primary"] * {{ color: var(--bg) !important; }}
    .stApp button[data-testid="stBaseButton-primary"]:hover,
    .stApp button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{ background: var(--fg); opacity: 0.85; }}
    [data-testid="stDialog"] [role="dialog"] .stButton > button {{ border: 2px solid var(--fg); color: var(--fg); border-radius: 999px; }}

    /* Tap-to-choose chips (pills and segmented controls) */
    [data-variant="pills"], [data-variant="segmented_control"] {{
        min-height: 2.6rem; padding: 0.4rem 1rem; border: 2px solid var(--line) !important;
        background: transparent !important; color: var(--fg) !important;
    }}
    [data-variant="pills"] p, [data-variant="segmented_control"] p {{ font-size: 1rem; color: inherit !important; }}
    [data-variant="pills"][aria-pressed="true"], [data-variant="segmented_control"][aria-checked="true"] {{
        background: var(--fg) !important; color: var(--bg) !important; border-color: var(--fg) !important;
    }}
    [data-variant="pills"][aria-pressed="true"] *, [data-variant="segmented_control"][aria-checked="true"] * {{
        color: var(--bg) !important;
    }}
    [data-variant="pills"][aria-pressed="true"] p::before,
    [data-variant="segmented_control"][aria-checked="true"] p::before {{ content: "\\2713  "; }}
    [data-variant="pills"]:hover, [data-variant="segmented_control"]:hover {{ border-color: var(--fg) !important; }}

    /* Round choices: an outlined circle, filled when chosen */
    [data-testid="stRadioOption"] > div > div:first-child {{
        background: transparent !important; border: 2px solid var(--fg) !important;
    }}
    [data-testid="stRadioOption"] > div > div:first-child > div {{ background: transparent !important; }}
    [data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {{ background: var(--fg) !important; }}
    [data-testid="stRadioOption"][data-selected="true"] > div > div:first-child > div {{ background: var(--bg) !important; }}
    /* Check boxes: an outlined square, filled with a check mark when ticked */
    [data-testid="stCheckbox"] label:has(input:not([role="switch"])) > div:not([data-testid]) {{
        background: transparent !important; border: 2px solid var(--fg) !important;
    }}
    [data-testid="stCheckbox"] label:has(input:not([role="switch"]):checked) > div:not([data-testid]) {{
        background: var(--fg) !important;
    }}
    [data-testid="stCheckbox"] label:has(input:not([role="switch"]):checked) > div:not([data-testid]) * {{
        color: var(--bg) !important; stroke: var(--bg) !important;
    }}
    /* Switches: a track that fills black (cream in dark) when on */
    [data-testid="stCheckbox"] label:has(input[role="switch"]) > div:not([data-testid]) {{
        background-color: var(--line) !important;
    }}
    [data-testid="stCheckbox"] label:has(input[role="switch"]:checked) > div:not([data-testid]) {{
        background-color: var(--fg) !important;
    }}
    [data-testid="stCheckbox"] label:has(input[role="switch"]) > div:not([data-testid]) > div {{
        background-color: var(--bg) !important;
    }}

    /* Text boxes, number boxes, drop-down lists and dates */
    .stApp input, .stApp textarea, [data-baseweb="input"], [data-baseweb="base-input"],
    [data-testid="stSelectbox"] [role="group"], [data-testid="stDateInput"] [role="group"],
    [data-testid="stNumberInput"] [role="group"], [data-testid="stNumberInputContainer"], [data-testid="stDateInputField"] {{
        background: var(--soft) !important; color: var(--fg) !important; border-color: var(--line) !important;
    }}
    [data-testid="stSelectbox"] *, [data-testid="stDateInput"] *, [data-testid="stNumberInput"] * {{ color: var(--fg); }}
    [data-testid="stSelectbox"] [role="group"] *, [data-testid="stDateInput"] [role="group"] *,
    [data-testid="stNumberInput"] button {{ background: transparent !important; }}
    .stApp input::placeholder {{ color: var(--muted) !important; }}
    /* The open list and calendar float outside the page, so they are painted here too */
    [role="listbox"], [role="option"], [role="dialog"]:has([role="grid"]), [role="grid"], [role="gridcell"] {{
        background: var(--soft) !important; color: var(--fg) !important;
    }}
    [role="listbox"] *, [role="grid"] *, [role="dialog"]:has([role="grid"]) * {{ color: var(--fg) !important; }}
    [role="option"]:hover, [role="option"][data-focused="true"], [role="option"][aria-selected="true"] {{
        background: var(--line) !important;
    }}
    [role="gridcell"] [data-selected="true"], [role="gridcell"] [aria-selected="true"] {{
        background: var(--fg) !important; color: var(--bg) !important;
    }}

    /* Card rows (ui.text_and_buttons): the text keeps room to read; past that, buttons move under it */
    [data-testid="stLayoutWrapper"]:has(> [class*="st-key-cardtext_"]) {{ min-width: min(100%, 15rem); }}

    /* Boxes, forms and fold-out sections */
    /* Only boxes drawn with a border show one: the others have no border style, so the width stays 0 */
    .stApp [data-testid="stVerticalBlock"], .stApp [data-testid="stForm"] {{
        border-width: 2px !important; border-color: var(--line) !important; border-radius: 14px !important;
    }}
    [data-testid="stExpander"] details {{ border: 2px solid var(--line); border-radius: 14px; background: transparent; }}
    [data-testid="stExpander"] summary {{ color: var(--fg) !important; background: transparent !important; }}
    [data-testid="stExpander"] summary:hover, [data-testid="stExpander"] details[open] > summary {{ background: var(--soft) !important; }}
    [data-testid="stExpander"] summary p {{ font-size: 1.05rem; }}
    [data-testid="stExpander"] summary svg {{ color: var(--fg); fill: var(--fg); }}

    /* Small tags (difficulty, season, evidence): black outlined pills */
    .stMarkdownBadge {{
        background: transparent !important; color: var(--fg) !important; border: 1.5px solid var(--fg);
        border-radius: 999px !important; padding: 0.05rem 0.55rem !important; font-weight: 600;
    }}
    .stMarkdownBadge * {{ color: var(--fg) !important; }}
    /* Gray words are quieter; orange words are warnings */
    .stMarkdownColoredText[style*="{_rgb(GRAY_TEXT)}"] {{ color: var(--muted) !important; }}
    .stMarkdownColoredText[style*="{_rgb(ORANGE_TEXT)}"] {{ color: var(--warn) !important; }}

    /* Messages */
    [data-testid="stAlert"] > div {{ background: var(--soft) !important; color: var(--fg) !important; }}
    [data-testid="stAlert"] * {{ color: var(--fg) !important; }}
    [data-testid="stAlert"] p {{ font-size: 1rem; }}

    /* Clear keyboard focus */
    .stApp button:focus-visible, .stApp input:focus-visible, summary:focus-visible, .stApp a:focus-visible {{
        outline: 3px solid var(--fg) !important; outline-offset: 3px;
    }}
    hr {{ border-color: var(--line) !important; }}

    /* Clear the bar across the top of the page, whatever the text size */
    [data-testid="stMainBlockContainer"] {{ padding-top: 80px !important; }}

    /* The settings strip stays the same small size whatever the text size, so it never fills a phone screen */
    .st-key-look_settings {{ gap: 0.5rem 1.2rem !important; margin-bottom: 0.4rem; }}
    .st-key-look_settings [data-testid="stWidgetLabel"] p {{ font-size: 15px !important; }}
    .st-key-look_settings [data-variant="segmented_control"] {{ min-height: 44px; padding: 4px 14px; }}
    .st-key-look_settings [data-variant="segmented_control"] p {{ font-size: 17px !important; }}
    /* Color switch: one button showing a half-filled circle, like the Recipe Finder */
    .st-key-invert_box .invert-label {{ font-size: 15px !important; font-weight: 600; margin: 0 0 0.25rem; }}
    .st-key-invert button {{
        width: 44px; height: 44px; min-height: 44px; padding: 0; border-radius: 50%;
        background: transparent !important; border: none !important;
        display: flex; align-items: center; justify-content: center;
    }}
    .st-key-invert button > div, .st-key-invert button p {{
        position: absolute; width: 1px; height: 1px; overflow: hidden !important; clip: rect(0 0 0 0);
        white-space: nowrap !important;
    }}
    .st-key-invert button::before {{
        content: ""; display: block; flex: 0 0 30px; width: 30px; height: 30px; box-sizing: border-box;
        border-radius: 50%; border: 2px solid var(--fg);
        background: linear-gradient(90deg, var(--fg) 50%, transparent 50%);
    }}
    .st-key-invert button:hover {{ background: var(--soft) !important; }}
</style>
"""
