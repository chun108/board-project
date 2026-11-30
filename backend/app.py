import os
import socket

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, jsonify, request

app = Flask(__name__)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "10.0.2.4"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "boarddb"),
    "user": os.getenv("DB_USER", "boarduser"),
    "password": os.getenv("DB_PASSWORD", "boardpass"),
    "connect_timeout": 3,
}

COLUMNS = ("id, title, content, "
           "to_char(created_at + interval '9 hours', 'YYYY-MM-DD HH24:MI') AS created_at")

table_ready = False


def run_query(sql, params=(), fetch=None):
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            if fetch == "one":
                result = cur.fetchone()
            elif fetch == "all":
                result = cur.fetchall()
            else:
                result = None
        conn.commit()
        return result
    finally:
        conn.close()


def read_post_body():
    data = request.get_json(silent=True) or {}
    return data.get("title", "").strip(), data.get("content", "").strip()


@app.before_request
def create_table():
    global table_ready
    if table_ready or not request.path.startswith("/api/posts"):
        return
    run_query("""
        CREATE TABLE IF NOT EXISTS posts (
            id SERIAL PRIMARY KEY,
            title VARCHAR(200) NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT NOW()
        )
    """)
    table_ready = True


@app.route("/api/health")
def health():
    return jsonify(status="ok", pod=socket.gethostname())


@app.route("/api/db-check")
def db_check():
    try:
        row = run_query("SELECT version() AS version", fetch="one")
        return jsonify(db="ok", version=row["version"])
    except Exception as e:
        return jsonify(db="error", detail=str(e)), 500


@app.route("/api/posts", methods=["GET"])
def list_posts():
    rows = run_query(f"SELECT {COLUMNS} FROM posts ORDER BY id DESC", fetch="all")
    return jsonify(rows)


@app.route("/api/posts", methods=["POST"])
def create_post():
    title, content = read_post_body()
    if not title or not content:
        return jsonify(error="제목과 내용을 입력하세요"), 400
    row = run_query(
        f"INSERT INTO posts (title, content) VALUES (%s, %s) RETURNING {COLUMNS}",
        (title, content), fetch="one")
    return jsonify(row), 201


@app.route("/api/posts/<int:post_id>", methods=["PUT"])
def update_post(post_id):
    title, content = read_post_body()
    if not title or not content:
        return jsonify(error="제목과 내용을 입력하세요"), 400
    row = run_query(
        f"UPDATE posts SET title = %s, content = %s WHERE id = %s RETURNING {COLUMNS}",
        (title, content, post_id), fetch="one")
    if row is None:
        return jsonify(error="not found"), 404
    return jsonify(row)


@app.route("/api/posts/<int:post_id>", methods=["DELETE"])
def delete_post(post_id):
    row = run_query("DELETE FROM posts WHERE id = %s RETURNING id", (post_id,), fetch="one")
    if row is None:
        return jsonify(error="not found"), 404
    return jsonify(deleted=post_id)
