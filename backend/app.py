from flask import Flask, request, jsonify, redirect, send_from_directory
from flask_cors import CORS
import os
import json
import string
import random
from urllib.parse import urlparse

app = Flask(__name__)
CORS(app)

DATA_FILE = os.path.join(os.path.dirname(__file__), "data.json")
BASE_URL = "http://127.0.0.1:5050"

# ---------------- Storage helpers ----------------
def load_data():
    if not os.path.exists(DATA_FILE):
        return {}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_data(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)

url_map = load_data()

# ---------------- Utilities ----------------
ALPHABET = string.ascii_letters + string.digits

def is_valid_url(u: str) -> bool:
    try:
        parsed = urlparse(u)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False

def generate_code(n=6):
    while True:
        code = "".join(random.choices(ALPHABET, k=n))
        if code not in url_map:
            return code

# ---------------- API Routes ----------------
@app.post("/api/shorten")
def shorten():
    body = request.get_json(silent=True) or {}
    long_url = (body.get("url") or "").strip()
    alias = (body.get("alias") or "").strip()

    if not long_url:
        return jsonify({"error": "Missing 'url'"}), 400
    if not is_valid_url(long_url):
        return jsonify({"error": "Please provide a valid http(s) URL."}), 400

    code = alias or generate_code()
    if alias:
        if not all(c in ALPHABET for c in alias) or not (3 <= len(alias) <= 20):
            return jsonify({"error": "Alias must be 3-20 alphanumeric characters."}), 400
        if code in url_map:
            return jsonify({"error": "Alias already in use."}), 409

    url_map[code] = {"url": long_url}
    save_data(url_map)

    return jsonify({
        "code": code,
        "short_url": f"{BASE_URL}/{code}",
        "url": long_url
    }), 201

@app.get("/api/list")
def list_all():
    items = [{"code": c, "short_url": f"{BASE_URL}/{c}", "url": v["url"]} for c, v in url_map.items()]
    items.sort(key=lambda x: x["code"])
    return jsonify(items), 200

@app.delete("/api/<code>")
def delete(code):
    if code not in url_map:
        return jsonify({"error": "Not found"}), 404
    del url_map[code]
    save_data(url_map)
    return jsonify({"ok": True}), 200

# ---------------- Redirect Route ----------------
@app.get("/<code>")
def go(code):
    entry = url_map.get(code)
    if not entry:
        return (
            "<h1>404</h1><p>Short code not found.</p>",
            404,
            {"Content-Type": "text/html; charset=utf-8"}
        )
    return redirect(entry["url"], code=302)

# ---------------- Serve Frontend ----------------
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))

@app.get("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.htm")

@app.get("/<path:path>")
def serve_static(path):
    if os.path.exists(os.path.join(FRONTEND_DIR, path)):
        return send_from_directory(FRONTEND_DIR, path)
    return redirect("/" + path)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5050"))
    app.run(host="0.0.0.0", port=port, debug=False)
