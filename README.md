# Учёт оборудования и рабочих мест

Учебное веб-приложение на Python, Flask, SQLite и Bootstrap 5.

Весь код и подробная инструкция находятся в папке [equipment-accounting](equipment-accounting/README.md).

## Быстрый запуск

```bash
cd equipment-accounting
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Откройте http://127.0.0.1:5000. При первом запуске автоматически создаётся база с тестовыми данными. Для установки зависимости нужен интернет; Bootstrap включён в проект.

Проверка: `python -m unittest discover -s tests -v` из папки `equipment-accounting`.
