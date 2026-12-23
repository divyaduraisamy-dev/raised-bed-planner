"""Whose garden is this?

On your computer there is one garden, owned by "local". Online, each person signs in with Google, and
their garden is saved under a code made from their Google account number with a one-way hash. The
database holds no email addresses, names or Google IDs.

The private settings (Google sign-in and the database address) live in .streamlit/secrets.toml on
this computer, which git ignores, and in the Secrets box of the app on Streamlit Community Cloud.
"""

from __future__ import annotations

import hashlib
import os
from contextlib import contextmanager
from contextvars import ContextVar

from garden import mode

LOCAL = "local"
PROVIDER = "google"

_acting_as: ContextVar[str | None] = ContextVar("garden_owner", default=None)


class NotSignedIn(RuntimeError):
    """The online version was asked for a garden before anyone signed in."""


@contextmanager
def acting_as(owner: str):
    """Use another owner for a while (the tests use this)."""
    token = _acting_as.set(owner)
    try:
        yield
    finally:
        _acting_as.reset(token)


def owner_for(google_sub: str) -> str:
    """The code a Google account's garden is saved under. The same account always gets the same code."""
    return "g_" + hashlib.sha256(f"google:{google_sub}".encode()).hexdigest()[:32]


def _user():
    import streamlit as st

    return st.user


def owner() -> str:
    forced = _acting_as.get()
    if forced:
        return forced
    if not mode.is_online():
        return LOCAL
    try:
        user = _user()
        signed_in = bool(user.is_logged_in)
        sub = user.get("sub") if signed_in else None
    except Exception as err:  # noqa: BLE001 (outside a Streamlit session)
        raise NotSignedIn("No one is signed in.") from err
    if not sub:
        raise NotSignedIn("No one is signed in.")
    return owner_for(str(sub))


# Private settings ---------------------------------------------------------------------------------


def _secrets() -> dict:
    try:
        import streamlit as st

        return st.secrets.to_dict()
    except Exception:  # noqa: BLE001 (no secrets file, or outside Streamlit)
        return {}


def sign_in_ready() -> bool:
    auth = _secrets().get("auth", {})
    google = auth.get(PROVIDER, {})
    needed = [auth.get("redirect_uri"), auth.get("cookie_secret"), google.get("client_id"),
              google.get("client_secret"), google.get("server_metadata_url")]
    return all(isinstance(v, str) and v.strip() for v in needed)


def database_url() -> str | None:
    """The online database's address: GARDEN_DATABASE_URL if set (tests), else the secrets file."""
    url = os.environ.get("GARDEN_DATABASE_URL") or _secrets().get("database", {}).get("url")
    return url.strip() if isinstance(url, str) and url.strip() else None


def has_garden() -> bool:
    """True when the app knows whose garden this is and can reach where it's saved."""
    if not mode.is_online():
        return True
    return sign_in_ready() and bool(database_url()) and bool(_user().is_logged_in)


# What people see ----------------------------------------------------------------------------------


def gate() -> None:
    """Online, show the sign-in page until someone signs in. Stops the page run until then."""
    import streamlit as st

    if not mode.is_online():
        return
    if not (sign_in_ready() and database_url()):
        st.title("Raised bed garden")
        st.info(
            "The online version isn't open yet: its sign-in or database settings are missing.",
            icon=":material/construction:",
        )
        st.stop()
    if not _user().is_logged_in:
        sign_in_page()
        st.stop()


def sign_in_page() -> None:
    import streamlit as st

    st.title("Raised bed garden")
    st.write(
        "A planner and season helper for raised bed gardens, written for first-time gardeners. Find your "
        "zone and frost dates, lay out your beds square by square, and see what the garden needs each day: "
        "watering, feeding, what to check for and when to pick."
    )
    with st.container(border=True):
        st.markdown("#### :material/lock: Sign in to save your garden")
        st.write(
            "Sign in with your Google account so your garden is still here next time, on any device. The app "
            "saves only what you enter: your ZIP code, beds, plant list, layouts and the tasks you mark done. "
            "It never sees your Google password, and its database keeps no email address or name, only a code "
            "made from your Google account. You can delete your garden at any time on the Sources and notes "
            "page."
        )
        st.button("Sign in with Google", icon=":material/login:", type="primary",
                  on_click=st.login, args=(PROVIDER,))


def sidebar_account() -> None:
    """Who is signed in, with a sign-out button (online only). Call inside the sidebar."""
    import streamlit as st

    if not mode.is_online():
        st.caption("Everything is saved on this computer only.")
        return
    user = _user()
    who = user.get("name") or user.get("email") or "you"
    st.caption(f"Signed in as {who}. Your garden is saved to your account.")
    st.button("Sign out", icon=":material/logout:", on_click=st.logout)
