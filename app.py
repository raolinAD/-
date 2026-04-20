from flask import Flask, request, render_template
from pathlib import Path
from datetime import datetime
import sqlite3
import json

app = Flask(__name__)
DB_FILE = Path("messages.db")
JSON_FILE = Path("messages.json")


def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def migrate_json_to_db():
    if not JSON_FILE.exists():
        return

    conn = get_connection()
    count = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]

    if count > 0:
        conn.close()
        return

    raw_messages = json.loads(JSON_FILE.read_text(encoding="utf-8"))

    for message in raw_messages:
        name = (message.get("name") or "").strip()
        content = (message.get("content") or "").strip()
        created_at = (message.get("created_at") or "").strip()

        if not name or not content:
            continue

        if not created_at:
            created_at = "较早之前"

        conn.execute(
            "INSERT INTO messages (name, content, created_at) VALUES (?, ?, ?)",
            (name, content, created_at)
        )

    conn.commit()
    conn.close()


def load_messages():
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, name, content, created_at FROM messages ORDER BY id ASC"
    ).fetchall()
    conn.close()

    return [
        {
            "id": row["id"],
            "name": row["name"],
            "content": row["content"],
            "created_at": row["created_at"]
        }
        for row in rows
    ]


def add_message(name, content):
    conn = get_connection()
    conn.execute(
        "INSERT INTO messages (name, content, created_at) VALUES (?, ?, ?)",
        (name, content, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()


def get_message_by_id(message_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT id, name, content, created_at FROM messages WHERE id = ?",
        (message_id,)
    ).fetchone()
    conn.close()
    return row


def update_message(message_id, name, content):
    conn = get_connection()
    conn.execute(
        "UPDATE messages SET name = ?, content = ? WHERE id = ?",
        (name, content, message_id)
    )
    conn.commit()
    conn.close()


def delete_message(message_id):
    conn = get_connection()
    conn.execute("DELETE FROM messages WHERE id = ?", (message_id,))
    conn.commit()
    conn.close()


init_db()
migrate_json_to_db()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/messages", methods=["GET", "POST"])
def messages_api():
    if request.method == "POST":
        data = request.get_json()
        name = (data.get("name") or "").strip()
        content = (data.get("content") or "").strip()

        if not name or not content:
            return {"error": "名字和留言不能为空。"}, 400

        add_message(name, content)
        return {"messages": load_messages()}

    return {"messages": load_messages()}


@app.route("/api/messages/<int:message_id>", methods=["PUT", "DELETE"])
def message_detail(message_id):
    target_message = get_message_by_id(message_id)

    if target_message is None:
        return {"error": "留言不存在。"}, 404

    if request.method == "DELETE":
        delete_message(message_id)
        return {"messages": load_messages()}

    data = request.get_json()
    name = (data.get("name") or "").strip()
    content = (data.get("content") or "").strip()

    if not name or not content:
        return {"error": "名字和留言不能为空。"}, 400

    update_message(message_id, name, content)
    return {"messages": load_messages()}


if __name__ == "__main__":
    app.run(debug=True)
