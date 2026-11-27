import sqlite3, random, string, os
from flask import Flask, g, request, jsonify, redirect
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST, Counter

DB_PATH = os.environ.get("DB_PATH", "/home/alim/sqlite-lab/test.db")

app = Flask(__name__)
LINKS_CREATED = Counter("links_created_total", "Number of created short links")
REDIRECTS = Counter("redirects_total", "Number of successful redirects")

@app.route("/health")
def health():
    return "ok"

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)

    return g.db

@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()

@app.route("/db-check")
def db_check():
    row = get_db().execute("SELECT COUNT(*) FROM links").fetchone()
    return str(row[0])

@app.route("/shorten", methods=["POST"])
def shorten():
    data = request.get_json()
    url = data.get("url")
    if not url:
        return jsonify({"error": "url required"}), 400
    code = "".join(random.choices(string.ascii_letters + string.digits, k=6))
    db = get_db()
    db.execute("INSERT INTO links (code, url) VALUES (?, ?)", (code, url))
    db.commit()
    LINKS_CREATED.inc()
    return jsonify({"code": code}), 201

@app.route("/<code>")
def go(code):
    row = get_db().execute("SELECT url FROM links WHERE code = ?", (code,)).fetchone()
    if row is None:
        return "not found", 404
    REDIRECTS.inc()
    return redirect(row[0])

def init_db():
    db = sqlite3.connect(DB_PATH)
    db.execute("CREATE TABLE IF NOT EXISTS links (code TEXT PRIMARY KEY, url TEXT)")
    db.commit()
    db.close()

@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
