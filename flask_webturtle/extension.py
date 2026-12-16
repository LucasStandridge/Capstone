"""The Flask extension: wires config, signals, and storage into an app."""

import logging
import time
from fnmatch import fnmatch
from functools import partial

from flask import abort, current_app, request, send_file, send_from_directory, session

from .config import (
    SESSION_FLAGGED,
    SESSION_LOADED_AT,
    apply_defaults,
    resolve_protected,
    validate_settings,
)
from .signals import DEFAULT_SIGNALS, SignalContext, total_score
from .storage import MemoryStorage

log = logging.getLogger("flask_webturtle")


class WebTurtle:
    """Serve decoy files to suspected scrapers.

    Usage:
        app = Flask(__name__)
        app.secret_key = ...           # must be set BEFORE init_app
        app.config["WEBTURTLE_PROTECTED"] = {...}
        WebTurtle(app)                 # or: guard = WebTurtle(); guard.init_app(app)

    One WebTurtle instance serves one app.
    """

    def __init__(self, app=None, storage=None):
        self.signals = list(DEFAULT_SIGNALS)
        self.storage = storage or MemoryStorage()
        self._resolved = {}
        if app is not None:
            self.init_app(app)

    def signal(self, func):
        """Decorator to add a custom signal: `@guard.signal` on f(ctx) -> int."""
        self.signals.append(func)
        return func

    def init_app(self, app):
        # 1. Defaults, then validation
        apply_defaults(app.config)
        validate_settings(app.config)
        self._resolved = resolve_protected(
            app.config["WEBTURTLE_PROTECTED"], app.root_path
        )

        # Without a secret key, sessions can't be read back
        if not app.secret_key:
            raise RuntimeError(
                "WebTurtle needs app.secret_key to be set before init_app()."
            )

        # 2. One route per protected prefix. partial() pre-fills `entry` for
        #    this route; a plain closure in a loop would bind every route to
        #    the LAST entry. enumerate() keeps endpoint names unique.
        for index, (prefix, entry) in enumerate(self._resolved.items()):
            app.add_url_rule(
                prefix + "<path:filename>",
                endpoint=f"webturtle_protected_{index}",
                view_func=partial(self._serve, entry=entry),
            )

        # 3. The honeypot
        app.add_url_rule(
            app.config["WEBTURTLE_HONEYPOT_PATH"],
            endpoint="webturtle_honeypot",
            view_func=self._honeypot,
        )

        # 4. Stamp the session whenever a visitor receives a real HTML page.
        app.after_request(self._stamp_session)

        app.extensions["webturtle"] = self

    # --- request handling -------------------------------------------------

    def _is_suspicious(self):
        config = current_app.config
        if not config["WEBTURTLE_ENABLED"]:
            return False

        ctx = SignalContext(
            request=request,
            session=session,
            config=config,
            storage=self.storage,
            now=time.time(),
        )
        score = total_score(ctx, self.signals)
        log.debug("webturtle score=%s for %s", score, request.path)
        return score >= config["WEBTURTLE_SCORE_THRESHOLD"]

    def _serve(self, filename, entry):
        patterns = entry["patterns"]
        # A filename outside the patterns is simply not part of the protected
        # set. It is rejected here and never reaches the bot check.
        if patterns and not any(fnmatch(filename, p) for p in patterns):
            abort(404)

        if self._is_suspicious():
            log.info("webturtle: serving decoy for %s", request.path)
            return send_file(entry["decoy"])

        # send_from_directory (not send_file on a joined path) is what blocks
        # '../' path-traversal attempts.
        return send_from_directory(entry["folder"], filename)

    def _honeypot(self):
        log.info("webturtle: honeypot hit from %s", request.remote_addr)
        session[SESSION_FLAGGED] = True
        return "", 404

    def _stamp_session(self, response):
        path = request.path
        honeypot = current_app.config["WEBTURTLE_HONEYPOT_PATH"]
        # Protected files and the honeypot don't count as "loading a page",
        # otherwise a scraper that never loads a page could stamp itself.
        if path == honeypot or path.startswith(tuple(self._resolved)):
            return response
        if (
            request.method == "GET"
            and response.status_code == 200
            and response.mimetype == "text/html"
        ):
            session[SESSION_LOADED_AT] = time.time()
        return response
