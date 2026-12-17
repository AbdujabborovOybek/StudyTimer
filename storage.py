"""Хранение данных StudyTimer: задачи, журнал сессий и настройки в JSON-файлах."""

import json
import os
from datetime import date, timedelta

# Файлы лежат рядом со скриптом
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TASKS_FILE = "tasks.json"
SESSIONS_FILE = "sessions.json"
SETTINGS_FILE = "settings.json"

# Длительности режимов в минутах и допустимые границы
DEFAULT_SETTINGS = {"work": 25, "short": 5, "long": 15}
MIN_MINUTES = 1
MAX_MINUTES = 90


def read_json(path, default):
    """Читает JSON-файл. Если файла нет или он повреждён - возвращает default."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    """Записывает данные в JSON-файл. Возвращает True, если запись удалась."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


class Storage:
    """Загружает и сохраняет задачи, сессии и настройки."""

    def __init__(self, base_dir=BASE_DIR):
        self.base_dir = base_dir
        self.tasks = self._load_tasks()
        self.sessions = self._load_sessions()
        self.settings = self._load_settings()

    def _path(self, name):
        return os.path.join(self.base_dir, name)

    # ---------- загрузка (с проверкой формата) ----------

    def _load_tasks(self):
        raw = read_json(self._path(TASKS_FILE), [])
        tasks = []
        if not isinstance(raw, list):
            return tasks
        for item in raw:
            if isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip():
                tasks.append({
                    "name": item["name"].strip(),
                    "done": bool(item.get("done", False)),
                    "pomodoros": self._to_int(item.get("pomodoros"), 0),
                })
        return tasks

    def _load_sessions(self):
        raw = read_json(self._path(SESSIONS_FILE), [])
        sessions = []
        if not isinstance(raw, list):
            return sessions
        for item in raw:
            if isinstance(item, dict) and isinstance(item.get("date"), str):
                sessions.append({
                    "date": item["date"],
                    "minutes": self._to_int(item.get("minutes"), 0),
                })
        return sessions

    def _load_settings(self):
        raw = read_json(self._path(SETTINGS_FILE), {})
        settings = dict(DEFAULT_SETTINGS)
        if isinstance(raw, dict):
            for key in settings:
                value = self._to_int(raw.get(key), settings[key])
                if MIN_MINUTES <= value <= MAX_MINUTES:
                    settings[key] = value
        return settings

    @staticmethod
    def _to_int(value, default):
        """Преобразует значение в int, при ошибке возвращает default."""
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    # ---------- сохранение ----------

    def save_tasks(self):
        return write_json(self._path(TASKS_FILE), self.tasks)

    def save_settings(self):
        return write_json(self._path(SETTINGS_FILE), self.settings)

    def add_session(self, minutes):
        """Добавляет в журнал завершённую рабочую сессию за сегодня."""
        self.sessions.append({"date": date.today().isoformat(), "minutes": minutes})
        return write_json(self._path(SESSIONS_FILE), self.sessions)

    # ---------- данные для статистики ----------

    def pomodoros_on(self, day):
        """Количество рабочих сессий за указанный день (объект date)."""
        key = day.isoformat()
        return sum(1 for s in self.sessions if s["date"] == key)

    def minutes_on(self, day):
        """Сумма минут фокуса за указанный день."""
        key = day.isoformat()
        return sum(s["minutes"] for s in self.sessions if s["date"] == key)

    def last_days(self, count=7):
        """Список (дата, число помидоров) за последние count дней, от старых к новым."""
        today = date.today()
        days = [today - timedelta(days=i) for i in range(count - 1, -1, -1)]
        return [(d, self.pomodoros_on(d)) for d in days]

    def done_tasks_count(self):
        return sum(1 for t in self.tasks if t["done"])
