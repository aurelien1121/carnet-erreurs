import sqlite3
import json
import os
from datetime import datetime
from flask import Flask, jsonify, request, render_template, g

app = Flask(__name__)
DATABASE = "carnet.db"


def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    with app.app_context():
        db = get_db()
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
        query += " AND (question LIKE ? OR answer LIKE ? OR tags LIKE ?)"
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]
    query += " ORDER BY created_at DESC"
    rows = db.execute(query, params).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/errors", methods=["POST"])
def create_error():
    data = request.json
    db = get_db()
    cursor = db.execute(
        "INSERT INTO errors (question, answer, subject, tags, source, difficulty) VALUES (?, ?, ?, ?, ?, ?)",
        (
            data["question"],
            data["answer"],
            data["subject"],
            data.get("tags", ""),
            data.get("source", ""),
            data.get("difficulty", 2),
        ),
    )
    db.commit()
    row = db.execute("SELECT * FROM errors WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return jsonify(dict(row)), 201


@app.route("/api/errors/<int:error_id>", methods=["GET"])
def get_error(error_id):
    db = get_db()
    row = db.execute("SELECT * FROM errors WHERE id = ?", (error_id,)).fetchone()
    if not row:
        return jsonify({"error": "Not found"}), 404
    return jsonify(dict(row))


@app.route("/api/errors/<int:error_id>", methods=["PUT"])
def update_error(error_id):
    data = request.json
    db = get_db()
    db.execute(
        "UPDATE errors SET question=?, answer=?, subject=?, tags=?, source=?, difficulty=? WHERE id=?",
        (
            data["question"],
            data["answer"],
            data["subject"],
            data.get("tags", ""),
            data.get("source", ""),
            data.get("difficulty", 2),
            error_id,
        ),
    )
    db.commit()
    row = db.execute("SELECT * FROM errors WHERE id = ?", (error_id,)).fetchone()
    return jsonify(dict(row))


@app.route("/api/errors/<int:error_id>", methods=["DELETE"])
def delete_error(error_id):
    db = get_db()
    db.execute("DELETE FROM errors WHERE id = ?", (error_id,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/errors/<int:error_id>/review", methods=["POST"])
def review_error(error_id):
    data = request.json
    correct = 1 if data.get("correct") else 0
    db = get_db()
    db.execute(
        "INSERT INTO reviews (error_id, correct) VALUES (?, ?)",
        (error_id, correct),
    )
    db.execute(
        """UPDATE errors SET
            review_count = review_count + 1,
            correct_count = correct_count + ?,
            last_reviewed = datetime('now')
           WHERE id = ?""",
        (correct, error_id),
    )
    db.commit()
    return jsonify({"ok": True})


# ---------- API Révision ----------

@app.route("/api/review/session", methods=["GET"])
def review_session():
    """Retourne les erreurs à réviser (priorité aux moins bien maîtrisées)."""
    db = get_db()
    subject = request.args.get("subject", "")
    limit = int(request.args.get("limit", 20))
    query = """
        SELECT *,
               CASE WHEN review_count = 0 THEN 0.0
                    ELSE CAST(correct_count AS REAL) / review_count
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
    rows = db.execute(query, params).fetchall()
    return jsonify([dict(r) for r in rows])


# ---------- API Statistiques ----------

@app.route("/api/stats", methods=["GET"])
def stats():
    db = get_db()

    total = db.execute("SELECT COUNT(*) as n FROM errors").fetchone()["n"]
    reviewed = db.execute("SELECT COUNT(*) as n FROM errors WHERE review_count > 0").fetchone()["n"]
    total_reviews = db.execute("SELECT COUNT(*) as n FROM reviews").fetchone()["n"]
    correct_reviews = db.execute("SELECT COUNT(*) as n FROM reviews WHERE correct=1").fetchone()["n"]

    by_subject = db.execute(
        """SELECT subject, COUNT(*) as count,
                  SUM(review_count) as reviews,
                  SUM(correct_count) as corrects
           FROM errors GROUP BY subject ORDER BY count DESC"""
    ).fetchall()

    recent = db.execute(
        """SELECT DATE(reviewed_at) as day, COUNT(*) as total, SUM(correct) as correct
           FROM reviews
           WHERE reviewed_at >= datetime('now', '-14 days')
           GROUP BY day ORDER BY day"""
    ).fetchall()

    hardest = db.execute(
        """SELECT *,
                  CASE WHEN review_count = 0 THEN NULL
                       ELSE CAST(correct_count AS REAL) / review_count
                  END AS success_rate
           FROM errors WHERE review_count >= 2
           ORDER BY success_rate ASC LIMIT 5"""
    ).fetchall()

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
    rows = db.execute(
        "SELECT subject, COUNT(*) as count FROM errors GROUP BY subject ORDER BY subject"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


# ---------- Frontend ----------

@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    is_local = port == 5000
    if is_local:
        import webbrowser, threading
        threading.Timer(0.8, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(host="0.0.0.0", debug=False, port=port)
