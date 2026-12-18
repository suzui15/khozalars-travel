"""Khozalars Travel — API бронирования (Flask + PostgreSQL/SQLite)."""
import datetime as dt
import os
import sqlite3
import uuid

from flask import Flask, jsonify, request, send_from_directory

DATABASE_URL = os.environ.get("DATABASE_URL", "")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "khozalars-admin")
SQLITE_PATH = os.environ.get("SQLITE_PATH", "/tmp/khozalars.db")
USE_PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))

if USE_PG:
    import psycopg2

    def connect():
        return psycopg2.connect(DATABASE_URL)

    def adapt(sql):
        return sql
else:
    def connect():
        c = sqlite3.connect(SQLITE_PATH)
        c.row_factory = sqlite3.Row
        return c

    def adapt(sql):
        return sql.replace("%s", "?")

DDL = (
    """CREATE TABLE IF NOT EXISTS units (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        price_per_day INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS bookings (
        code TEXT PRIMARY KEY,
        unit_id TEXT NOT NULL,
        name TEXT NOT NULL,
        phone TEXT NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        created_at TEXT NOT NULL)""",
)

UNITS = [
    ("whole-house", "Дом целиком (до 6 гостей)", 13000),
    ("room", "Комната в гостевом доме", 6000),
]

_here = os.path.dirname(os.path.abspath(__file__))
_static = os.path.join(_here, "site")
if not os.path.isdir(_static):
    _static = os.path.abspath(os.path.join(_here, "..", "site"))
app = Flask(__name__, static_folder=_static, static_url_path="")


def init_db():
    """Создаёт таблицы, заселяет юниты и демо-брони (идемпотентно)."""
    with connect() as c:
        cur = c.cursor()
        for stmt in DDL:
            cur.execute(adapt(stmt))
        for uid, title, price in UNITS:
            cur.execute(adapt(
                "INSERT INTO units (id, title, price_per_day) VALUES (%s, %s, %s)"
                " ON CONFLICT (id) DO UPDATE SET title = EXCLUDED.title,"
                " price_per_day = EXCLUDED.price_per_day"), (uid, title, price))
        cur.execute("SELECT COUNT(*) FROM bookings")
        if cur.fetchone()[0] == 0 and os.environ.get("SEED_DEMO", "1") != "0":
            today = dt.date.today()
            demo = [
                ("demo1", "whole-house", today + dt.timedelta(days=3), today + dt.timedelta(days=6)),
                ("demo2", "room", today + dt.timedelta(days=10), today + dt.timedelta(days=14)),
                ("demo3", "room", today + dt.timedelta(days=21), today + dt.timedelta(days=23)),
            ]
            for code, uid, s, e in demo:
                cur.execute(adapt(
                    "INSERT INTO bookings (code, unit_id, name, phone, start_date, end_date, created_at)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (code) DO NOTHING"),
                    (code, uid, "Демо-бронь", "—", s.isoformat(), e.isoformat(),
                     dt.datetime.now().isoformat(timespec="seconds")))
        c.commit()


def unit_exists(uid):
    with connect() as c:
        cur = c.cursor()
        cur.execute(adapt("SELECT 1 FROM units WHERE id = %s"), (uid,))
        return cur.fetchone() is not None


@app.get("/healthz")
def healthz():
    return jsonify(ok=True)


@app.get("/api/units")
def units():
    with connect() as c:
        cur = c.cursor()
        cur.execute("SELECT id, title, price_per_day FROM units ORDER BY price_per_day DESC")
        rows = cur.fetchall()
    keys = ("id", "title", "price")
    return jsonify([dict(zip(keys, r)) for r in rows])


@app.get("/api/availability")
def availability():
    uid = request.args.get("unit", "")
    if not unit_exists(uid):
        return jsonify(error="unknown_unit"), 400
    today = dt.date.today().isoformat()
    with connect() as c:
        cur = c.cursor()
        cur.execute(adapt(
            "SELECT start_date, end_date, name FROM bookings"
            " WHERE unit_id = %s AND end_date > %s ORDER BY start_date"), (uid, today))
        rows = cur.fetchall()
    return jsonify(booked=[{"start": r[0], "end": r[1], "guest": r[2]} for r in rows])


@app.post("/api/book")
def book():
    d = request.get_json(silent=True) or {}
    uid = d.get("unit", "")
    name = (d.get("name") or "").strip()
    phone = (d.get("phone") or "").strip()
    start, end = d.get("start", ""), d.get("end", "")
    if not unit_exists(uid):
        return jsonify(error="unknown_unit"), 400
    if len(name) < 2:
        return jsonify(error="bad_name"), 400
    if len(phone) < 6:
        return jsonify(error="bad_phone"), 400
    try:
        s, e = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    except ValueError:
        return jsonify(error="bad_dates"), 400
    today = dt.date.today()
    if s < today:
        return jsonify(error="past_date"), 400
    if s >= e:
        return jsonify(error="bad_range"), 400
    with connect() as c:
        cur = c.cursor()
        cur.execute(adapt(
            "SELECT start_date, end_date FROM bookings"
            " WHERE unit_id = %s AND start_date < %s AND end_date > %s"), (uid, end, start))
        overlap = cur.fetchall()
        if overlap:
            c.rollback()
            return jsonify(error="dates_taken",
                           booked=[{"start": r[0], "end": r[1]} for r in overlap]), 409
        code = uuid.uuid4().hex[:8].upper()
        cur.execute(adapt(
            "INSERT INTO bookings (code, unit_id, name, phone, start_date, end_date, created_at)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s)"),
            (code, uid, name, phone, start, end, dt.datetime.now().isoformat(timespec="seconds")))
        c.commit()
    return jsonify(ok=True, code=code)


@app.get("/api/bookings")
def bookings():
    if request.headers.get("X-Admin-Key") != ADMIN_KEY:
        return jsonify(error="forbidden"), 403
    with connect() as c:
        cur = c.cursor()
        cur.execute("SELECT code, unit_id, name, phone, start_date, end_date, created_at"
                    " FROM bookings ORDER BY created_at DESC")
        rows = cur.fetchall()
    keys = ("code", "unit", "name", "phone", "start", "end", "created")
    return jsonify([dict(zip(keys, r)) for r in rows])


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
