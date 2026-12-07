import time
from collections import defaultdict, deque
from flask import session

WINDOW_SECONDS = 10
MAX_HITS = 20
recent_hits = defaultdict(deque)

def session_score(req):
    score = 0
    loaded_at = session.get("loaded_at")

    score += rate_score(req)

    if loaded_at is None:
        score += 50          
    elif time.time() - loaded_at > 3600:
        score += 20          

    if session.get("flagged"):
        score += 100         

    if check_headers(req):
        score += 100

    print(score)
    return score

def is_suspected_bot(request):
    score = session_score(request)
    if score > 45:
        return True

    return False

def client_key(req):
    return (req.remote_addr, req.headers.get("User-Agent", "" ))

def rate_score(req):
    now = time.time()
    hits = recent_hits[client_key(req)]
    hits.append(now)

    while hits and now - hits[0] > WINDOW_SECONDS:
        hits.popleft()

    return 50 if len(hits) > MAX_HITS else 0


def check_headers(request):

    ua = request.headers.get("User-Agent", "")

    suspicious = [
        "GPTBot",
        "ClaudeBot",
        "CCBot"
    ]

    return any(bot in ua for bot in suspicious)

