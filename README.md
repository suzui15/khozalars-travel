# Khozalars Travel — Уштулу, Чегемское ущелье

Сайт туристической базы в селе Уштулу (КБР) с онлайн-бронированием аренды
и базой данных PostgreSQL в Docker.

## Структура

```
khozalars-travel/
├── docker-compose.yml      # Postgres 16 + API, одной командой
├── db/
│   └── init.sql            # схема БД: таблицы units и bookings
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt    # flask, psycopg2, gunicorn
│   └── app.py              # API бронирования + раздача сайта
└── site/
    └── index.html          # фронтенд (лендинг + календарь брони)
```

## Запуск

```bash
cd khozalars-travel
docker compose up --build
```

Сайт: http://localhost:8000

## API

| Метод | Путь | Описание |
| --- | --- | --- |
| GET  | `/healthz` | проверка живости |
| GET  | `/api/units` | объекты аренды и цены |
| GET  | `/api/availability?unit=room&year=2027&month=1` | занятые даты |
| POST | `/api/book` | бронь: `{unit, name, phone, start, end}` |
| GET  | `/api/bookings` | все брони, только с заголовком `X-Admin-Key` |

- Даты в формате ISO `YYYY-MM-DD`; `end` — день выезда, не входит в бронь.
- Пересечение дат проверяется на сервере: занятый диапазон возвращает `409 dates_taken`.
- Номер дня `end` может быть днём заезда следующей брони (выезд/заезд в один день разрешён).

## Администрирование

Список всех броней:

```bash
curl -H "X-Admin-Key: khozalars-admin" http://localhost:8000/api/bookings
```

Ключ меняется через переменную `ADMIN_KEY` в `docker-compose.yml`.
Данные хранятся в docker-томе `pgdata` и переживают перезапуск контейнеров.

## Демо-данные

При первом старте в БД появляются 3 демо-брони (ближайшие даты), чтобы
занятые дни были видны в календаре сразу. Отключается переменной
`SEED_DEMO=0` в сервисе `api`.

## Без Docker (разработка)

```bash
pip install flask
cd backend && python3 app.py   # без DATABASE_URL работает на SQLite
```
