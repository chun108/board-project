# ===== 게시판 백엔드 (Java의 Spring @RestController 같은 역할) =====
import os
import socket
import psycopg2
import psycopg2.extras
from flask import Flask, jsonify, request

app = Flask(__name__)

# DB 접속 정보: 환경변수에서 읽음 (K8s Secret으로 주입 예정). 두 번째 값은 기본값
DB = {
    "host":     os.getenv("DB_HOST", "10.0.2.4"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "dbname":   os.getenv("DB_NAME", "boarddb"),
    "user":     os.getenv("DB_USER", "boarduser"),
    "password": os.getenv("DB_PASSWORD", "boardpass"),
    "connect_timeout": 3,
}


# SQL 실행 헬퍼. Java의 try { ... } finally { conn.close(); } 와 동일
def query(sql, params=(), fetch=None):
    conn = psycopg2.connect(**DB)
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)          # %s 자리에 params 바인딩 (PreparedStatement)
            if fetch == "all":
                result = cur.fetchall()
            elif fetch == "one":
                result = cur.fetchone()
            else:
                result = None
        conn.commit()
        return result
    finally:
        conn.close()


# 테이블 자동 생성 (첫 /api/posts 요청 때 1번만)
_table_ready = False

@app.before_request                    # Java: 모든 요청 전에 실행되는 Filter
def ensure_table():
    global _table_ready
    if not _table_ready and request.path.startswith("/api/posts"):
        query("""CREATE TABLE IF NOT EXISTS posts (
                     id SERIAL PRIMARY KEY,
                     title VARCHAR(200) NOT NULL,
                     content TEXT NOT NULL,
                     created_at TIMESTAMP DEFAULT NOW())""")
        _table_ready = True


SELECT_COLS = "id, title, content, to_char(created_at, 'YYYY-MM-DD HH24:MI:SS') AS created_at"


# ---------- 헬스체크 (K8s probe용, DB 안 건드림) ----------
@app.route("/api/health")
def health():
    return jsonify(status="ok", pod=socket.gethostname())


# ---------- DB 연결 확인 (시연용) ----------
@app.route("/api/db-check")
def db_check():
    try:
        row = query("SELECT version() AS v", fetch="one")
        return jsonify(db="ok", version=row["v"])
    except Exception as e:
        return jsonify(db="error", detail=str(e)), 500


# ---------- 목록 조회 (GET /api/posts) ----------
@app.route("/api/posts", methods=["GET"])
def list_posts():
    rows = query(f"SELECT {SELECT_COLS} FROM posts ORDER BY id DESC", fetch="all")
    return jsonify(rows)


# ---------- 작성 (POST /api/posts) ----------
@app.route("/api/posts", methods=["POST"])
def create_post():
    data = request.get_json(silent=True) or {}
    title, content = data.get("title", "").strip(), data.get("content", "").strip()
    if not title or not content:
        return jsonify(error="title, content 필수"), 400
    row = query(f"INSERT INTO posts (title, content) VALUES (%s, %s) RETURNING {SELECT_COLS}",
                (title, content), fetch="one")
    return jsonify(row), 201


# ---------- 수정 (PUT /api/posts/<id>) ----------
@app.route("/api/posts/<int:post_id>", methods=["PUT"])
def update_post(post_id):
    data = request.get_json(silent=True) or {}
    title, content = data.get("title", "").strip(), data.get("content", "").strip()
    if not title or not content:
        return jsonify(error="title, content 필수"), 400
    row = query(f"UPDATE posts SET title=%s, content=%s WHERE id=%s RETURNING {SELECT_COLS}",
                (title, content, post_id), fetch="one")
    if row is None:
        return jsonify(error="not found"), 404
    return jsonify(row)


# ---------- 삭제 (DELETE /api/posts/<id>) ----------
@app.route("/api/posts/<int:post_id>", methods=["DELETE"])
def delete_post(post_id):
    row = query("DELETE FROM posts WHERE id=%s RETURNING id", (post_id,), fetch="one")
    if row is None:
        return jsonify(error="not found"), 404
    return jsonify(deleted=post_id)

# app.run() 없음 → 서버 실행은 Dockerfile의 gunicorn이 담당
