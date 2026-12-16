"""Scoring signals

A signal is a function that takes a SignalContext and returns the points it
adds to a request's suspicion score. 
"""

from dataclasses import dataclass
from typing import Any, Mapping

from .config import SESSION_FLAGGED, SESSION_LOADED_AT


@dataclass(frozen=True)
class SignalContext:
    request: Any
    session: Mapping
    config: Mapping
    storage: Any
    now: float  # injected, so tests can control time


def _points(ctx, name):
    return ctx.config["WEBTURTLE_WEIGHTS"][name]


def client_key(request):
    """Who counts as 'one client' for rate limiting: (IP, user agent).

    Keying on the IP alone is stricter, but risks lumping together 
    visitors behind one shared network.
    """
    return (request.remote_addr, request.headers.get("User-Agent", ""))


def rate_signal(ctx):
    """Too many hits inside the window. Also records this hit (the only stateful signal)."""
    count = ctx.storage.record_hit(
        client_key(ctx.request), ctx.now, ctx.config["WEBTURTLE_RATE_WINDOW"]
    )
    if count > ctx.config["WEBTURTLE_REQUEST_RATE_LIMIT"]:
        return _points(ctx, "rate_limit")
    return 0


def session_age_signal(ctx):
    """Never loaded a real page (no timestamp), or loaded one long ago."""
    loaded_at = ctx.session.get(SESSION_LOADED_AT)
    if loaded_at is None:
        return _points(ctx, "no_session")
    if ctx.now - loaded_at > ctx.config["WEBTURTLE_SESSION_MAX_AGE"]:
        return _points(ctx, "stale_session")
    return 0


def flagged_signal(ctx):
    """Previously fell for the honeypot."""
    return _points(ctx, "flagged") if ctx.session.get(SESSION_FLAGGED) else 0


def user_agent_signal(ctx):
    """User agent contains a known bot name (case-insensitive)."""
    ua = ctx.request.headers.get("User-Agent", "").lower()
    names = list(ctx.config["WEBTURTLE_BOT_USER_AGENTS"]) + list(
        ctx.config["WEBTURTLE_EXTRA_USER_AGENTS"]
    )
    if any(name.lower() in ua for name in names):
        return _points(ctx, "user_agent")
    return 0


DEFAULT_SIGNALS = (
    rate_signal,
    session_age_signal,
    flagged_signal,
    user_agent_signal,
)


def total_score(ctx, signals):
    # A list, not a short-circuiting any(): every signal must run on every
    # request, because rate_signal records the hit as a side effect.
    return sum([signal(ctx) for signal in signals])
