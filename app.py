from flask import Flask, render_template, send_from_directory, request, session, Response
from detect import is_suspected_bot
import time, os
from dotenv import load_dotenv

app = Flask(__name__)
from werkzeug.middleware.proxy_fix import ProxyFix
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

load_dotenv()
app.secret_key = os.getenv("KEY")

@app.route("/")
def index():
    session["loaded_at"] = time.time()
    return render_template("index.html")


@app.route("/ai-images/<filename>")
def ai_image(filename):
    if is_suspected_bot(request):
        print("Bot found! Sending junk")
        return send_from_directory("scrambled", 'IMG_E1047.JPG')
    print("?", filename)

    return send_from_directory(
        "ai-images",
        filename)

@app.route("/protected-text/<filename>")
def ai_text(filename):
    if is_suspected_bot(request):
        print("Bot found! Sending text junk")
        return send_from_directory("scrambled-text", "lorem.txt")

    return send_from_directory("protected-text", filename)

@app.route("/robots.txt")
def robots():
    body = (
        "User-agent: *\n"
        "Disallow: /archive-private/\n"
    ) 
    return Response(body, mimetype="text/plain")

@app.route("/archive-private/")
def secret_page():
    print("baited")
    session["flagged"] = True
    return "", 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)