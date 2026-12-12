"""Веб-приложение «Учёт оборудования и рабочих мест».

Стек: Python 3 + Flask + SQLite + Jinja2 + Bootstrap 5.

Структура маршрутов:
    GET  /                          — главная: сводная таблица оборудования
                                        (поиск + фильтры + статистика + CSV)
    GET  /equipment/new             — форма добавления оборудования
    POST /equipment/new             — сохранить новое оборудование
    GET  /equipment/<id>/edit       — форма редактирования
    POST /equipment/<id>/edit       — сохранить изменения
    POST /equipment/<id>/delete     — удалить (только POST + confirm)
    GET  /employees                 — сотрудники + количество техники (GROUP BY / COUNT)
    GET  /employees/new             — форма добавления сотрудника
    POST /employees/new             — сохранить сотрудника
    GET  /departments               — отделы + счётчики
    GET  /export.csv                — выгрузка отфильтрованного списка в CSV

Запуск:  python app.py   ->  http://127.0.0.1:5000
"""
import csv
import io
import sqlite3

from flask import (
    Flask,
    Response,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from database import get_db, init_db

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-in-production"  # нужен для flash-сообщений

# Справочники для форм и фильтров (совпадают с ТЗ)
STATUSES = ["В работе", "В ремонте", "На складе"]
CATEGORIES = ["ПК", "Ноутбук", "Монитор", "Периферия", "Принтер", "Другое"]
PER_PAGE = 10  # записей на странице списка оборудования


# ---------------------------------------------------------------------------
# Подключение к БД на каждый запрос (Flask-паттерн: g + teardown)
# ---------------------------------------------------------------------------
@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def db():
    if "db" not in g:
        g.db = get_db()
    return g.db


# ---------------------------------------------------------------------------
# Вспомогательные запросы
# ---------------------------------------------------------------------------
def get_departments():
    return db().execute("SELECT * FROM departments ORDER BY name").fetchall()


def get_employees_for_select():
    """Сотрудники для <select>: ФИО + отдел, чтобы было понятно, кто есть кто."""
    return db().execute(
        """
        SELECT e.id, e.full_name, d.name AS department_name
        FROM employees e
        JOIN departments d ON d.id = e.department_id
        ORDER BY e.full_name
        """
    ).fetchall()


def get_equipment_or_404(equipment_id):
    row = db().execute(
        "SELECT * FROM equipment WHERE id = ?", (equipment_id,)
    ).fetchone()
    return row


def build_equipment_query(args):
    """Собрать SQL для сводной таблицы из GET-параметров.

    Главный запрос практики — LEFT JOIN трёх таблиц:
    оборудование всегда показывается, даже если employee_id IS NULL
    (техника на складе). Поэтому именно LEFT JOIN, а не JOIN.
    """
    q = (args.get("q") or "").strip()
    status = (args.get("status") or "").strip()
    department_id = (args.get("department_id") or "").strip()
    category = (args.get("category") or "").strip()

    sql = """
        SELECT
            eq.id,
            eq.inventory_number,
            eq.title,
            eq.category,
            eq.status,
            eq.employee_id,
            emp.full_name  AS owner_name,
            d.name         AS department_name
        FROM equipment eq
        LEFT JOIN employees emp ON emp.id = eq.employee_id
        LEFT JOIN departments d   ON d.id = emp.department_id
        WHERE 1 = 1
    """
    params = []

    # Поиск по названию или инвентарному номеру (LIKE, без учёта регистра
    # для латиницы/цифр; для кириллицы SQLite LIKE регистронезависим
    # только для ASCII — этого достаточно для учебных целей).
    if q:
        sql += " AND (eq.title LIKE ? OR eq.inventory_number LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like])

    if status:
        sql += " AND eq.status = ?"
        params.append(status)

    if category:
        sql += " AND eq.category = ?"
        params.append(category)

    # Фильтр по отделу идёт через сотрудника-владельца.
    # Техника «на складе» (без владельца) в этот фильтр не попадает —
    # это корректно: у неё нет отдела.
    if department_id:
        sql += " AND emp.department_id = ?"
        params.append(department_id)

    sql += " ORDER BY eq.inventory_number"
    return sql, params


def get_stats():
    """Карточки статистики на главной странице."""
    conn = db()
    total = conn.execute("SELECT COUNT(*) AS c FROM equipment").fetchone()["c"]
    by_status = {
        row["status"]: row["c"]
        for row in conn.execute(
            "SELECT status, COUNT(*) AS c FROM equipment GROUP BY status"
        ).fetchall()
    }
    employees_count = conn.execute(
        "SELECT COUNT(*) AS c FROM employees"
    ).fetchone()["c"]
    departments_count = conn.execute(
        "SELECT COUNT(*) AS c FROM departments"
    ).fetchone()["c"]
    return {
        "total": total,
        "in_work": by_status.get("В работе", 0),
        "in_repair": by_status.get("В ремонте", 0),
        "in_stock": by_status.get("На складе", 0),
        "employees": employees_count,
        "departments": departments_count,
    }


def validate_equipment(form):
    """Серверная валидация. Возвращает (очищенные данные, список ошибок)."""
    data = {
        "inventory_number": (form.get("inventory_number") or "").strip(),
        "title": (form.get("title") or "").strip(),
        "category": (form.get("category") or "").strip(),
        "status": (form.get("status") or "").strip(),
        "employee_id": (form.get("employee_id") or "").strip(),
    }
    errors = []

    if not data["inventory_number"]:
        errors.append("Инвентарный номер обязателен для заполнения.")
    if not data["title"]:
        errors.append("Наименование оборудования обязательно.")
    if data["category"] not in CATEGORIES:
        errors.append("Выберите корректную категорию.")
    if data["status"] not in STATUSES:
        errors.append("Выберите корректный статус.")

    # Правило согласованности: без владельца техника — на складе.
    # Если владелец не выбран, статус принудительно = «На складе»,
    # чтобы в БД не было противоречия «На складе + закреплена».
    if not data["employee_id"]:
        data["status"] = "На складе"
        data["employee_id"] = None
    else:
        try:
            employee_id = int(data["employee_id"])
            if not 1 <= employee_id <= 9223372036854775807 or not db().execute(
                "SELECT 1 FROM employees WHERE id = ?", (employee_id,)
            ).fetchone():
                raise ValueError
            data["employee_id"] = employee_id
        except ValueError:
            errors.append("Выберите корректного владельца.")
            data["employee_id"] = None
        if data["status"] == "На складе":
            errors.append("Для статуса «На складе» выберите вариант без владельца.")

    return data, errors


# ---------------------------------------------------------------------------
# Главная страница: сводная таблица + поиск + фильтры + статистика
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    sql, params = build_equipment_query(request.args)

    # Пагинация: считаем общее число, режем LIMIT/OFFSET.
    count_sql = f"SELECT COUNT(*) AS c FROM ({sql})"
    total = db().execute(count_sql, params).fetchone()["c"]

    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
    page = min(page, total_pages)
    offset = (page - 1) * PER_PAGE

    items = db().execute(sql + " LIMIT ? OFFSET ?", (*params, PER_PAGE, offset)).fetchall()

    return render_template(
        "index.html",
        items=items,
        stats=get_stats(),
        departments=get_departments(),
        statuses=STATUSES,
        categories=CATEGORIES,
        # текущие значения фильтров — чтобы форма не «слетала»
        q=request.args.get("q", ""),
        status=request.args.get("status", ""),
        department_id=request.args.get("department_id", ""),
        category=request.args.get("category", ""),
        page=page,
        total_pages=total_pages,
        total=total,
    )


# ---------------------------------------------------------------------------
# Создание оборудования
# ---------------------------------------------------------------------------
@app.route("/equipment/new", methods=["GET", "POST"])
def equipment_new():
    if request.method == "POST":
        data, errors = validate_equipment(request.form)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "equipment_form.html",
                item=data,
                employees=get_employees_for_select(),
                statuses=STATUSES,
                categories=CATEGORIES,
                form_title="Добавить оборудование",
            ), 400

        try:
            db().execute(
                """
                INSERT INTO equipment
                    (inventory_number, title, category, status, employee_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    data["inventory_number"],
                    data["title"],
                    data["category"],
                    data["status"],
                    data["employee_id"],
                ),
            )
            db().commit()
        except sqlite3.IntegrityError:
            # UNIQUE(inventory_number) — понятное сообщение вместо падения
            db().rollback()
            flash(
                f"Инвентарный номер «{data['inventory_number']}» уже существует. "
                "Укажите уникальный номер.",
                "danger",
            )
            return render_template(
                "equipment_form.html",
                item=data,
                employees=get_employees_for_select(),
                statuses=STATUSES,
                categories=CATEGORIES,
                form_title="Добавить оборудование",
            ), 400

        flash("Оборудование успешно добавлено.", "success")
        return redirect(url_for("index"))

    return render_template(
        "equipment_form.html",
        item={},
        employees=get_employees_for_select(),
        statuses=STATUSES,
        categories=CATEGORIES,
        form_title="Добавить оборудование",
    )


# ---------------------------------------------------------------------------
# Редактирование оборудования
# ---------------------------------------------------------------------------
@app.route("/equipment/<int:equipment_id>/edit", methods=["GET", "POST"])
def equipment_edit(equipment_id):
    item = get_equipment_or_404(equipment_id)
    if item is None:
        flash("Запись не найдена.", "danger")
        return redirect(url_for("index"))

    if request.method == "POST":
        data, errors = validate_equipment(request.form)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "equipment_form.html",
                item={**dict(item), **data},
                employees=get_employees_for_select(),
                statuses=STATUSES,
                categories=CATEGORIES,
                form_title="Редактировать оборудование",
            ), 400

        try:
            db().execute(
                """
                UPDATE equipment
                SET inventory_number = ?,
                    title = ?,
                    category = ?,
                    status = ?,
                    employee_id = ?
                WHERE id = ?
                """,
                (
                    data["inventory_number"],
                    data["title"],
                    data["category"],
                    data["status"],
                    data["employee_id"],
                    equipment_id,
                ),
            )
            db().commit()
        except sqlite3.IntegrityError:
            db().rollback()
            flash(
                f"Инвентарный номер «{data['inventory_number']}» уже существует. "
                "Укажите уникальный номер.",
                "danger",
            )
            return render_template(
                "equipment_form.html",
                item={**dict(item), **data},
                employees=get_employees_for_select(),
                statuses=STATUSES,
                categories=CATEGORIES,
                form_title="Редактировать оборудование",
            ), 400

        flash("Изменения сохранены.", "success")
        return redirect(url_for("index"))

    return render_template(
        "equipment_form.html",
        item=dict(item),
        employees=get_employees_for_select(),
        statuses=STATUSES,
        categories=CATEGORIES,
        form_title="Редактировать оборудование",
    )


# ---------------------------------------------------------------------------
# Удаление оборудования (только POST, подтверждение — в шаблоне через JS)
# ---------------------------------------------------------------------------
@app.route("/equipment/<int:equipment_id>/delete", methods=["POST"])
def equipment_delete(equipment_id):
    item = get_equipment_or_404(equipment_id)
    if item is None:
        flash("Запись не найдена.", "danger")
        return redirect(url_for("index"))

    db().execute("DELETE FROM equipment WHERE id = ?", (equipment_id,))
    db().commit()
    flash(
        f"Оборудование «{item['title']}» ({item['inventory_number']}) удалено.",
        "success",
    )
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Сотрудники: GROUP BY + COUNT (доп. задача из ТЗ)
# ---------------------------------------------------------------------------
@app.route("/employees")
def employees():
    rows = db().execute(
        """
        SELECT
            emp.id,
            emp.full_name,
            emp.position,
            d.name AS department_name,
            COUNT(eq.id) AS equipment_count
        FROM employees emp
        JOIN departments d ON d.id = emp.department_id
        LEFT JOIN equipment eq ON eq.employee_id = emp.id
        GROUP BY emp.id
        ORDER BY d.name, emp.full_name
        """
    ).fetchall()
    return render_template("employees.html", employees=rows)


@app.route("/employees/new", methods=["GET", "POST"])
def employee_new():
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        position = (request.form.get("position") or "").strip()
        department_id = (request.form.get("department_id") or "").strip()

        errors = []
        if not full_name:
            errors.append("ФИО сотрудника обязательно.")
        if not position:
            errors.append("Должность обязательна.")
        try:
            department_id = int(department_id)
            if not 1 <= department_id <= 9223372036854775807 or not db().execute(
                "SELECT 1 FROM departments WHERE id = ?", (department_id,)
            ).fetchone():
                raise ValueError
        except ValueError:
            errors.append("Выберите корректный отдел.")
            department_id = None

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "employee_form.html",
                departments=get_departments(),
                form_title="Добавить сотрудника",
            ), 400

        db().execute(
            "INSERT INTO employees (full_name, position, department_id) VALUES (?, ?, ?)",
            (full_name, position, int(department_id)),
        )
        db().commit()
        flash("Сотрудник успешно добавлен.", "success")
        return redirect(url_for("employees"))

    return render_template(
        "employee_form.html",
        departments=get_departments(),
        form_title="Добавить сотрудника",
    )


# ---------------------------------------------------------------------------
# Отделы: сводка по каждому отделу
# ---------------------------------------------------------------------------
@app.route("/departments")
def departments():
    rows = db().execute(
        """
        SELECT
            d.id,
            d.name,
            COUNT(DISTINCT emp.id) AS employees_count,
            COUNT(eq.id)           AS equipment_count
        FROM departments d
        LEFT JOIN employees emp ON emp.department_id = d.id
        LEFT JOIN equipment eq  ON eq.employee_id = emp.id
        GROUP BY d.id
        ORDER BY d.name
        """
    ).fetchall()
    return render_template("departments.html", departments=rows)


# ---------------------------------------------------------------------------
# Экспорт отфильтрованного списка в CSV (доп. задача из ТЗ)
# ---------------------------------------------------------------------------
@app.route("/export.csv")
def export_csv():
    sql, params = build_equipment_query(request.args)
    rows = db().execute(sql, params).fetchall()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")  # «;» — удобно для RU Excel
    writer.writerow(
        ["Инв. номер", "Название", "Категория", "Статус", "Владелец", "Отдел"]
    )
    for r in rows:
        writer.writerow(
            [
                r["inventory_number"],
                r["title"],
                r["category"],
                r["status"],
                r["owner_name"] or "На складе",
                r["department_name"] or "—",
            ]
        )

    # BOM (\ufeff) — чтобы Excel правильно показал кириллицу
    csv_text = "\ufeff" + output.getvalue()
    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=equipment_export.csv"},
    )


# ---------------------------------------------------------------------------
# Запуск
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
