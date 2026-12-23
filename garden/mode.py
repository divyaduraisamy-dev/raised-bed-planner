"""Is the app running on your computer or online?

At localhost it is the computer version: no sign-in, and the garden is saved in data/garden.db.
Anywhere else (Streamlit Community Cloud) it is the online version: people sign in with Google, and
each garden is saved in the online database under that person's account.

Set GARDEN_MODE=local or GARDEN_MODE=online to force one or the other (for example to try the online
version on this computer). The app on Streamlit Community Cloud sets GARDEN_MODE = "online" in its
Secrets box, so it never relies on the browser address, which a visitor could fake.
"""

from __future__ import annotations

import os
from urllib.parse import urlparse

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def is_local_url(url: str | None) -> bool:
    """True for http://localhost:8575 and friends (and when there's no browser at all, as in tests)."""
    if not url:
        return True
    host = (urlparse(url).hostname or "").lower()
    return host in LOCAL_HOSTS or host.endswith(".localhost")


def _forced() -> str:
    value = os.environ.get("GARDEN_MODE", "")
    if not value:
        try:
            import streamlit as st

            value = str(st.secrets.get("GARDEN_MODE", ""))
        except Exception:  # noqa: BLE001 (no secrets file, or outside Streamlit)
            value = ""
    return value.strip().lower()


def is_online() -> bool:
    forced = _forced()
    if forced in {"local", "online"}:
        return forced == "online"
    try:
        import streamlit as st

        url = st.context.url
    except Exception:  # noqa: BLE001 (outside a Streamlit session)
        url = None
    return not is_local_url(url)
