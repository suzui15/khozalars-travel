-- Khozalars Travel — схема БД (применяется автоматически при старте контейнера db)
CREATE TABLE IF NOT EXISTS units (
    id            TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    price_per_day INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    code       TEXT PRIMARY KEY,
    unit_id    TEXT NOT NULL,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    start_date TEXT NOT NULL,          -- дата заезда (включительно), ISO
    end_date   TEXT NOT NULL,          -- дата выезда (не входит в бронь), ISO
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_bookings_unit_dates
    ON bookings (unit_id, start_date, end_date);

INSERT INTO units (id, title, price_per_day) VALUES
    ('whole-house', 'Дом целиком (до 6 гостей)', 13000),
    ('room',        'Комната в гостевом доме',   6000)
ON CONFLICT (id) DO NOTHING;
