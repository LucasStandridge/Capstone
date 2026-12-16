import os

from dotenv import load_dotenv
from flask import Flask, Response, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from Capstone.flask_webturtle import WebTurtle

load_dotenv()

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

app.secret_key = os.getenv("KEY")

# --- WebTurtle settings (everything is optional except WEBTURTLE_PROTECTED) ---
app.config["WEBTURTLE_PROTECTED"] = {
    "/ai-images/": {
        "folder": "carapace/images",      # relative to this file's folder
        "decoy": "incubation/chawlie.JPG",
    },
    # script.js fetches /protected-text/<file>, so this prefix must match it.
    "/protected-text/": {
        "folder": "carapace/text",
        "decoy": "incubation/lorem.txt",
        "patterns": ["*.txt"],
    },
}
app.config["WEBTURTLE_SCORE_THRESHOLD"] = 45
app.config["WEBTURTLE_HONEYPOT_PATH"] = "/archive-private/"
app.config["WEBTURTLE_REQUEST_RATE_LIMIT"] = 20
app.config["WEBTURTLE_RATE_WINDOW"] = 10
app.config["WEBTURTLE_BOT_USER_AGENTS"] = ["GPTBot", "ClaudeBot", "CCBot"]

guard = WebTurtle(app)


@app.route("/")
def index():
    # WebTurtle stamps the session whenever a visitor receives an HTML page.
    return render_template("index.html")


@app.route("/robots.txt")
def robots():
    # Stays in the host app. The honeypot path must match WEBTURTLE_HONEYPOT_PATH.
    body = "User-agent: *\nDisallow: /archive-private/\n"
    return Response(body, mimetype="text/plain")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
