"""
طبقة قاعدة البيانات - SQLite
تدير جدولين: accounts (حسابات تويتر) و tweets (التغريدات المجدولة)
"""
import sqlite3
import json
import os
from datetime import datetime
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scheduler.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db_cursor():
    conn = get_connection()
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    finally:
        conn.close()


def init_db():
    with db_cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                consumer_key TEXT NOT NULL,
                consumer_secret TEXT NOT NULL,
                access_token TEXT NOT NULL,
                access_token_secret TEXT NOT NULL,
                active INTEGER DEFAULT 1,
                created_at TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tweets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                media_paths TEXT,
                scheduled_time TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                posted_tweet_id TEXT,
                error_message TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (account_id) REFERENCES accounts (id) ON DELETE CASCADE
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                level TEXT DEFAULT 'info',
                created_at TEXT NOT NULL
            )
        """)


# ---------------- Accounts ----------------

def add_account(name, consumer_key, consumer_secret, access_token, access_token_secret):
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO accounts
               (name, consumer_key, consumer_secret, access_token, access_token_secret, active, created_at)
               VALUES (?, ?, ?, ?, ?, 1, ?)""",
            (name, consumer_key, consumer_secret, access_token, access_token_secret,
             datetime.now().isoformat())
        )
        return cur.lastrowid


def update_account(account_id, name, consumer_key, consumer_secret, access_token, access_token_secret):
    with db_cursor() as cur:
        cur.execute(
            """UPDATE accounts SET name=?, consumer_key=?, consumer_secret=?,
               access_token=?, access_token_secret=? WHERE id=?""",
            (name, consumer_key, consumer_secret, access_token, access_token_secret, account_id)
        )


def delete_account(account_id):
    with db_cursor() as cur:
        cur.execute("DELETE FROM accounts WHERE id=?", (account_id,))


def toggle_account_active(account_id, active):
    with db_cursor() as cur:
        cur.execute("UPDATE accounts SET active=? WHERE id=?", (1 if active else 0, account_id))


def get_accounts():
    with db_cursor() as cur:
        cur.execute("SELECT * FROM accounts ORDER BY name")
        return [dict(r) for r in cur.fetchall()]


def get_account_by_id(account_id):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM accounts WHERE id=?", (account_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def get_account_by_name(name):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM accounts WHERE name=?", (name,))
        row = cur.fetchone()
        return dict(row) if row else None


# ---------------- Tweets ----------------

def add_tweet(account_id, text, scheduled_time, media_paths=None):
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO tweets (account_id, text, media_paths, scheduled_time, status, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (account_id, text, json.dumps(media_paths or []), scheduled_time,
             datetime.now().isoformat())
        )
        return cur.lastrowid


def update_tweet(tweet_id, text=None, scheduled_time=None, media_paths=None):
    fields, values = [], []
    if text is not None:
        fields.append("text=?"); values.append(text)
    if scheduled_time is not None:
        fields.append("scheduled_time=?"); values.append(scheduled_time)
    if media_paths is not None:
        fields.append("media_paths=?"); values.append(json.dumps(media_paths))
    if not fields:
        return
    values.append(tweet_id)
    with db_cursor() as cur:
        cur.execute(f"UPDATE tweets SET {', '.join(fields)} WHERE id=?", values)


def delete_tweet(tweet_id):
    with db_cursor() as cur:
        cur.execute("DELETE FROM tweets WHERE id=?", (tweet_id,))


def get_tweets(status=None):
    with db_cursor() as cur:
        if status:
            cur.execute("""
                SELECT tweets.*, accounts.name AS account_name
                FROM tweets JOIN accounts ON tweets.account_id = accounts.id
                WHERE status=? ORDER BY scheduled_time ASC
            """, (status,))
        else:
            cur.execute("""
                SELECT tweets.*, accounts.name AS account_name
                FROM tweets JOIN accounts ON tweets.account_id = accounts.id
                ORDER BY scheduled_time ASC
            """)
        return [dict(r) for r in cur.fetchall()]


def get_due_tweets():
    now = datetime.now().isoformat()
    with db_cursor() as cur:
        cur.execute("""
            SELECT tweets.*, accounts.* , tweets.id AS tweet_id
            FROM tweets JOIN accounts ON tweets.account_id = accounts.id
            WHERE tweets.status='pending' AND tweets.scheduled_time<=? AND accounts.active=1
        """, (now,))
        return [dict(r) for r in cur.fetchall()]


def mark_tweet_posted(tweet_id, posted_tweet_id):
    with db_cursor() as cur:
        cur.execute(
            "UPDATE tweets SET status='posted', posted_tweet_id=?, error_message=NULL WHERE id=?",
            (posted_tweet_id, tweet_id)
        )


def mark_tweet_failed(tweet_id, error_message):
    with db_cursor() as cur:
        cur.execute(
            "UPDATE tweets SET status='failed', error_message=? WHERE id=?",
            (error_message, tweet_id)
        )


# ---------------- Logs ----------------

def add_log(message, level="info"):
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO logs (message, level, created_at) VALUES (?, ?, ?)",
            (message, level, datetime.now().isoformat())
        )


def get_logs(limit=200):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]
