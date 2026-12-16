"""
Default settings, validation, and path resolution for flask-webturtle.
"""

import copy
from pathlib import Path

SESSION_LOADED_AT = "_webturtle_loaded_at"
SESSION_FLAGGED = "_webturtle_flagged"

DEFAULTS = {
    # Master switch. When False, protected routes still serve real files but
    # never serve decoys, so the site keeps working while you debug.
    "WEBTURTLE_ENABLED": True,
    # {url_prefix: {"folder": ..., "decoy": ..., "patterns": [...] (optional)}}
    # Relative paths resolve against app.root_path, not the working directory.
    "WEBTURTLE_PROTECTED": {},
    # A request is treated as a bot when its total score is >= this value.
    "WEBTURTLE_SCORE_THRESHOLD": 45,
    "WEBTURTLE_HONEYPOT_PATH": "/archive-private/",
    # More than REQUEST_RATE_LIMIT hits inside RATE_WINDOW seconds adds points.
    "WEBTURTLE_REQUEST_RATE_LIMIT": 20,
    "WEBTURTLE_RATE_WINDOW": 10,
    # Seconds since the last page load before the session counts as stale.
    "WEBTURTLE_SESSION_MAX_AGE": 3600,
    "WEBTURTLE_BOT_USER_AGENTS": ["GPTBot", "ClaudeBot", "CCBot"],
    # Added to the list above, so users can extend without replacing.
    "WEBTURTLE_EXTRA_USER_AGENTS": [],
    # Points each signal adds. Users may override any subset.
    "WEBTURTLE_WEIGHTS": {
        "rate_limit": 50,
        "no_session": 50,
        "stale_session": 20,
        "flagged": 100,
        "user_agent": 100,
    },
}

ALLOWED_ENTRY_KEYS = {"folder", "decoy", "patterns"}


def apply_defaults(config):
    """Fill in anything the user didn't set. Mutates `config` in place."""
    for key, value in DEFAULTS.items():
        # deepcopy so apps never share (and accidentally mutate) one list/dict.
        config.setdefault(key, copy.deepcopy(value))

    # WEIGHTS is merged rather than replaced, so overriding one weight keeps
    # the others. Unknown names are rejected because they are almost always typos.
    user_weights = config["WEBTURTLE_WEIGHTS"]
    if not isinstance(user_weights, dict):
        raise TypeError("WEBTURTLE_WEIGHTS must be a dict")
    unknown = set(user_weights) - set(DEFAULTS["WEBTURTLE_WEIGHTS"])
    if unknown:
        raise ValueError(
            f"WEBTURTLE_WEIGHTS has unknown signal name(s): {sorted(unknown)}. "
            f"Valid names: {sorted(DEFAULTS['WEBTURTLE_WEIGHTS'])}"
        )
    config["WEBTURTLE_WEIGHTS"] = {**DEFAULTS["WEBTURTLE_WEIGHTS"], **user_weights}


def _check_number(config, key, *, integer=False, minimum=1):
    value = config[key]
    expected = int if integer else (int, float)
    # bool is a subclass of int in Python, so True would otherwise pass.
    if isinstance(value, bool) or not isinstance(value, expected):
        kind = "an int" if integer else "a number"
        raise TypeError(f"{key} must be {kind}, got {type(value).__name__}")
    if value < minimum:
        raise ValueError(f"{key} must be at least {minimum}, got {value}")


def _check_str_list(config, key):
    value = config[key]
    if not isinstance(value, (list, tuple)) or not all(isinstance(v, str) for v in value):
        raise TypeError(f"{key} must be a list of strings")


def validate_settings(config):
    """Check every non-path setting. Raises a clear error naming the key."""
    if not isinstance(config["WEBTURTLE_ENABLED"], bool):
        raise TypeError("WEBTURTLE_ENABLED must be True or False")

    _check_number(config, "WEBTURTLE_SCORE_THRESHOLD")
    _check_number(config, "WEBTURTLE_REQUEST_RATE_LIMIT", integer=True)
    _check_number(config, "WEBTURTLE_RATE_WINDOW")
    _check_number(config, "WEBTURTLE_SESSION_MAX_AGE")

    honeypot = config["WEBTURTLE_HONEYPOT_PATH"]
    if not isinstance(honeypot, str) or not honeypot.startswith("/"):
        raise ValueError("WEBTURTLE_HONEYPOT_PATH must be a string starting with '/'")

    _check_str_list(config, "WEBTURTLE_BOT_USER_AGENTS")
    _check_str_list(config, "WEBTURTLE_EXTRA_USER_AGENTS")

    for name, points in config["WEBTURTLE_WEIGHTS"].items():
        if isinstance(points, bool) or not isinstance(points, (int, float)):
            raise TypeError(f"WEBTURTLE_WEIGHTS[{name!r}] must be a number")


def normalize_prefix(prefix):
    """Guarantee a leading and trailing slash so `prefix + '<path:filename>'` works."""
    if not prefix.startswith("/"):
        prefix = "/" + prefix
    if not prefix.endswith("/"):
        prefix += "/"
    return prefix


def resolve_protected(protected, root_path):
    """Validate WEBTURTLE_PROTECTED and return it with absolute Paths.

    Returns {normalized_prefix: {"folder": Path, "decoy": Path, "patterns": list}}.
    Every problem raises at startup, naming the offending entry, instead of
    surfacing as a 500 the first time a bot hits the route.
    """
    if not isinstance(protected, dict):
        raise TypeError("WEBTURTLE_PROTECTED must be a dict of {url_prefix: settings}")

    root = Path(root_path)
    resolved = {}

    for raw_prefix, entry in protected.items():
        label = f"WEBTURTLE_PROTECTED[{raw_prefix!r}]"

        if not isinstance(raw_prefix, str):
            raise TypeError(f"{label}: the URL prefix must be a string")
        if not isinstance(entry, dict):
            raise TypeError(f"{label}: must be a dict with 'folder' and 'decoy'")

        unknown = set(entry) - ALLOWED_ENTRY_KEYS
        if unknown:
            raise ValueError(
                f"{label}: unknown key(s) {sorted(unknown)}. "
                f"Allowed: {sorted(ALLOWED_ENTRY_KEYS)}"
            )
        for required in ("folder", "decoy"):
            if required not in entry:
                raise ValueError(f"{label}: missing required key {required!r}")

        # root / "relative/path" stays under root. root / "/rooted/path" would
        # silently jump to the drive root, which is why the error below prints
        # the fully resolved path.
        folder = root / entry["folder"]
        if not folder.is_dir():
            raise FileNotFoundError(f"{label}: folder does not exist: {folder}")

        decoy = root / entry["decoy"]
        if not decoy.is_file():
            raise FileNotFoundError(f"{label}: decoy file does not exist: {decoy}")

        patterns = entry.get("patterns", [])
        if not isinstance(patterns, (list, tuple)) or not all(
            isinstance(p, str) for p in patterns
        ):
            raise TypeError(f"{label}: 'patterns' must be a list of strings")

        prefix = normalize_prefix(raw_prefix)
        if prefix in resolved:
            raise ValueError(f"{label}: duplicate prefix after normalizing to {prefix!r}")

        resolved[prefix] = {
            "folder": folder,
            "decoy": decoy,
            "patterns": list(patterns),
        }

    return resolved
