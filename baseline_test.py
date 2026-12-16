import time
import requests

BASE = "https://lucasstandridge.pythonanywhere.com/"
TARGET = f"{BASE}/protected-text/p1.txt"

REAL = open("protected-text/p1.txt", encoding="utf-8").read().strip()
JUNK = open("scrambled-text/lorem.txt", encoding="utf-8").read().strip()

def classify(resp):
    body = resp.text.strip()
    if body == REAL:
        return "REAL"
    if body == JUNK:
        return "JUNK"
    return f"OTHER (status {resp.status_code})"

def test_direct_load():
    # no page load, no cookies
    r = requests.get(TARGET)
    print("A  direct hit, no cookie:      ", classify(r))

def test_real_text():
    # loads the page first, keeps cookies
    s = requests.Session()
    s.get(BASE + "/")
    r = s.get(TARGET)
    print("B  page first, cookies kept:   ", classify(r))

def test_hits_honeypot():
    # honeypot, then protected text
    s = requests.Session()
    s.get(BASE + "/")
    s.get(BASE + "/archive-private/")
    r = s.get(TARGET)
    print("C  after honeypot hit:         ", classify(r))

def test_request_limit():
    # burst of requests, then check the last one
    s = requests.Session()
    s.get(BASE + "/")
    results = [classify(s.get(TARGET)) for _ in range(30)]
    first_junk = results.index("JUNK") if "JUNK" in results else None
    print(f"D  burst of 30: first JUNK at request #{first_junk}")

if __name__ == "__main__":
    for t in (test_direct_load, test_real_text, test_hits_honeypot, test_request_limit):
        t()
        time.sleep(12)   # let the rate window (10s) clear between tests