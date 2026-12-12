"""Работа с базой данных SQLite.

Модуль отвечает только за подключение и инициализацию БД.
Вся бизнес-логика (маршруты) находится в app.py — так код легче читать
и объяснять на защите практики.
"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "equipment.db")
SCHEMA_FILE = os.path.join(BASE_DIR, "schema.sql")


def get_db():
    """Открыть соединение с SQLite.

    - row_factory = sqlite3.Row: строки доступны как dict (row["title"])
      и как кортеж — удобно в шаблонах Jinja2.
    - PRAGMA foreign_keys = ON: SQLite по умолчанию НЕ проверяет FK,
      включаем проверку явно.
    """
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.create_function("casefold", 1, lambda value: value.casefold() if value is not None else None, deterministic=True)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Создать таблицы и заполнить тестовыми данными, если БД пустая.

    Схема и seed лежат в schema.sql — один файл и для приложения,
    и для проверяющего (видно DDL + INSERT без запуска кода).
    """
    with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = get_db()
    try:
        # Начальные данные загружаются только при создании базы: повторный
        # запуск не должен возвращать удалённое пользователем оборудование.
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='equipment'"
        ).fetchone()
        if not exists:
            conn.executescript(schema_sql)
            conn.commit()
    finally:
        conn.close()
