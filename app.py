import os
import json
from datetime import datetime
from flask import Flask, jsonify, request, render_template, g

app = Flask(__name__)

# Support both PostgreSQL (production) and SQLite (local dev)
DATABASE_URL = os.environ.get("DATABASE_URL")
USE_POSTGRES = DATABASE_URL is not None

if USE_POSTGRES:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        if USE_POSTGRES:
            db = g._database = psycopg2.connect(DATABASE_URL)
        else:
            import sqlite3
            db = g._database = sqlite3.connect("carnet.db")
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def execute_query(query, params=()):
    """Execute query with automatic parameter conversion."""
    db = get_db()
    if USE_POSTGRES:
        query_pg = query.replace("?", "%s")
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute(query_pg, params)
        if query_pg.strip().upper().startswith("SELECT"):
            return cur.fetchall()
        db.commit()
        return cur
    else:
        cur = db.execute(query, params)
        if query.strip().upper().startswith("SELECT"):
            return cur.fetchall()
        db.commit()
        return cur


def init_db():
    db = get_db()
    try:
        if USE_POSTGRES:
            cur = db.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS errors (
                    id SERIAL PRIMARY KEY,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    tags TEXT DEFAULT '',
                    source TEXT DEFAULT '',
                    difficulty INTEGER DEFAULT 2,
                    created_at TIMESTAMP DEFAULT NOW(),
                    last_reviewed TIMESTAMP,
                    review_count INTEGER DEFAULT 0,
                    correct_count INTEGER DEFAULT 0
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS reviews (
                    id SERIAL PRIMARY KEY,
                    error_id INTEGER NOT NULL REFERENCES errors(id) ON DELETE CASCADE,
                    reviewed_at TIMESTAMP DEFAULT NOW(),
                    correct INTEGER NOT NULL
                )
            """)
            db.commit()
        else:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    tags TEXT DEFAULT '',
                    source TEXT DEFAULT '',
                    difficulty INTEGER DEFAULT 2,
                    created_at TEXT DEFAULT (datetime('now')),
                    last_reviewed TEXT,
                    review_count INTEGER DEFAULT 0,
                    correct_count INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    error_id INTEGER NOT NULL,
                    reviewed_at TEXT DEFAULT (datetime('now')),
                    correct INTEGER NOT NULL,
                    FOREIGN KEY (error_id) REFERENCES errors(id) ON DELETE CASCADE
                );
            """)
            db.commit()
    except Exception as e:
        print(f"Error initializing DB: {e}")
        db.rollback()


# ---------- API Erreurs ----------

@app.route("/api/errors", methods=["GET"])
def list_errors():
    db = get_db()
    subject = request.args.get("subject", "")
    search = request.args.get("search", "")
    query = "SELECT * FROM errors WHERE 1=1"
    params = []
    if subject:
        query += " AND subject = ?"
        params.append(subject)
    if search:
        query += " AND (question ILIKE ? OR answer ILIKE ? OR tags ILIKE ?)"
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]
    query += " ORDER BY created_at DESC"

    if USE_POSTGRES:
        query = query.replace("?", "%s").replace("ILIKE", "ILIKE")
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute(query, params)
        rows = cur.fetchall()
    else:
        query = query.replace("ILIKE", "LIKE")
        rows = db.execute(query, params).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/errors", methods=["POST"])
def create_error():
    data = request.json
    db = get_db()
    query = "INSERT INTO errors (question, answer, subject, tags, source, difficulty) VALUES (?, ?, ?, ?, ?, ?) RETURNING id"
    params = (data["question"], data["answer"], data["subject"], data.get("tags", ""), data.get("source", ""), data.get("difficulty", 2))

    if USE_POSTGRES:
        query = query.replace("?", "%s")
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute(query, params)
        row = cur.fetchone()
        db.commit()
        error_id = row['id']
    else:
        cur = db.execute(query.replace(" RETURNING id", ""), params)
        db.commit()
        error_id = cur.lastrowid
        row = db.execute("SELECT * FROM errors WHERE id = ?", (error_id,)).fetchone()

    return jsonify(dict(row) if isinstance(row, dict) else dict(row)), 201


@app.route("/api/errors/<int:error_id>", methods=["GET"])
def get_error(error_id):
    db = get_db()
    query = "SELECT * FROM errors WHERE id = ?"
    if USE_POSTGRES:
        query = query.replace("?", "%s")
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute(query, (error_id,))
        row = cur.fetchone()
    else:
        row = db.execute(query, (error_id,)).fetchone()

    if not row:
        return jsonify({"error": "Not found"}), 404
    return jsonify(dict(row) if isinstance(row, dict) else dict(row))


@app.route("/api/errors/<int:error_id>", methods=["PUT"])
def update_error(error_id):
    data = request.json
    db = get_db()
    query = "UPDATE errors SET question=?, answer=?, subject=?, tags=?, source=?, difficulty=? WHERE id=?"
    params = (data["question"], data["answer"], data["subject"], data.get("tags", ""), data.get("source", ""), data.get("difficulty", 2), error_id)

    if USE_POSTGRES:
        query = query.replace("?", "%s")
        cur = db.cursor()
        cur.execute(query, params)
        db.commit()
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT * FROM errors WHERE id = %s", (error_id,))
        row = cur.fetchone()
    else:
        db.execute(query, params)
        db.commit()
        row = db.execute("SELECT * FROM errors WHERE id = ?", (error_id,)).fetchone()

    return jsonify(dict(row) if isinstance(row, dict) else dict(row))


@app.route("/api/errors/<int:error_id>", methods=["DELETE"])
def delete_error(error_id):
    db = get_db()
    query = "DELETE FROM errors WHERE id = ?"
    if USE_POSTGRES:
        query = query.replace("?", "%s")
        cur = db.cursor()
        cur.execute(query, (error_id,))
    else:
        db.execute(query, (error_id,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/errors/<int:error_id>/review", methods=["POST"])
def review_error(error_id):
    data = request.json
    correct = 1 if data.get("correct") else 0
    db = get_db()
    now = datetime.now().isoformat()

    if USE_POSTGRES:
        cur = db.cursor()
        cur.execute("INSERT INTO reviews (error_id, correct, reviewed_at) VALUES (%s, %s, %s)", (error_id, correct, now))
        cur.execute("""UPDATE errors SET review_count = review_count + 1, correct_count = correct_count + %s, last_reviewed = %s WHERE id = %s""", (correct, now, error_id))
    else:
        db.execute("INSERT INTO reviews (error_id, correct) VALUES (?, ?)", (error_id, correct))
        db.execute("""UPDATE errors SET review_count = review_count + 1, correct_count = correct_count + ?, last_reviewed = datetime('now') WHERE id = ?""", (correct, error_id))

    db.commit()
    return jsonify({"ok": True})


# ---------- API Révision ----------

@app.route("/api/review/session", methods=["GET"])
def review_session():
    db = get_db()
    subject = request.args.get("subject", "")
    limit = int(request.args.get("limit", 20))

    query = """
        SELECT *,
               CASE WHEN review_count = 0 THEN 0.0
                    ELSE CAST(correct_count AS FLOAT) / review_count
               END AS success_rate
        FROM errors
        WHERE 1=1
    """
    params = []
    if subject:
        query += " AND subject = ?"
        params.append(subject)
    query += " ORDER BY success_rate ASC, last_reviewed ASC NULLS FIRST LIMIT ?"
    params.append(limit)

    if USE_POSTGRES:
        query = query.replace("?", "%s")
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute(query, params)
        rows = cur.fetchall()
    else:
        query = query.replace(" NULLS FIRST", "")
        rows = db.execute(query, params).fetchall()

    return jsonify([dict(r) for r in rows])


# ---------- API Statistiques ----------

@app.route("/api/stats", methods=["GET"])
def stats():
    db = get_db()

    if USE_POSTGRES:
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT COUNT(*) as n FROM errors")
        total = cur.fetchone()['n']
        cur.execute("SELECT COUNT(*) as n FROM errors WHERE review_count > 0")
        reviewed = cur.fetchone()['n']
        cur.execute("SELECT COUNT(*) as n FROM reviews")
        total_reviews = cur.fetchone()['n']
        cur.execute("SELECT COUNT(*) as n FROM reviews WHERE correct=1")
        correct_reviews = cur.fetchone()['n']

        cur.execute("""SELECT subject, COUNT(*) as count, SUM(review_count) as reviews, SUM(correct_count) as corrects
                       FROM errors GROUP BY subject ORDER BY count DESC""")
        by_subject = cur.fetchall()

        cur.execute("""SELECT DATE(reviewed_at)::TEXT as day, COUNT(*) as total, SUM(correct) as correct
                       FROM reviews WHERE reviewed_at >= NOW() - INTERVAL '14 days'
                       GROUP BY DATE(reviewed_at) ORDER BY day""")
        recent = cur.fetchall()

        cur.execute("""SELECT *, CASE WHEN review_count = 0 THEN NULL ELSE CAST(correct_count AS FLOAT) / review_count END AS success_rate
                       FROM errors WHERE review_count >= 2
                       ORDER BY success_rate ASC LIMIT 5""")
        hardest = cur.fetchall()
    else:
        total = db.execute("SELECT COUNT(*) as n FROM errors").fetchone()["n"]
        reviewed = db.execute("SELECT COUNT(*) as n FROM errors WHERE review_count > 0").fetchone()["n"]
        total_reviews = db.execute("SELECT COUNT(*) as n FROM reviews").fetchone()["n"]
        correct_reviews = db.execute("SELECT COUNT(*) as n FROM reviews WHERE correct=1").fetchone()["n"]

        by_subject = db.execute("""SELECT subject, COUNT(*) as count, SUM(review_count) as reviews, SUM(correct_count) as corrects
                                   FROM errors GROUP BY subject ORDER BY count DESC""").fetchall()

        recent = db.execute("""SELECT DATE(reviewed_at) as day, COUNT(*) as total, SUM(correct) as correct
                              FROM reviews WHERE reviewed_at >= datetime('now', '-14 days')
                              GROUP BY day ORDER BY day""").fetchall()

        hardest = db.execute("""SELECT *, CASE WHEN review_count = 0 THEN NULL ELSE CAST(correct_count AS REAL) / review_count END AS success_rate
                               FROM errors WHERE review_count >= 2
                               ORDER BY success_rate ASC LIMIT 5""").fetchall()

    return jsonify({
        "total": total,
        "reviewed": reviewed,
        "total_reviews": total_reviews,
        "correct_reviews": correct_reviews,
        "by_subject": [dict(r) for r in by_subject],
        "recent_activity": [dict(r) for r in recent],
        "hardest": [dict(r) for r in hardest],
    })


@app.route("/api/subjects", methods=["GET"])
def subjects():
    db = get_db()
    if USE_POSTGRES:
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT subject, COUNT(*) as count FROM errors GROUP BY subject ORDER BY subject")
        rows = cur.fetchall()
    else:
        rows = db.execute("SELECT subject, COUNT(*) as count FROM errors GROUP BY subject ORDER BY subject").fetchall()

    return jsonify([dict(r) for r in rows])


# ---------- Frontend ----------

# Flag pour initialiser la BD une seule fois
_db_initialized = False

@app.before_request
def init_db_once():
    global _db_initialized
    if not _db_initialized:
        try:
            init_db()
            _db_initialized = True
        except Exception as e:
            print(f"Warning: DB init failed on request: {e}")


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    init_db()
    if not USE_POSTGRES:  # Only auto-open in dev mode
        import webbrowser, threading
        threading.Timer(0.8, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
