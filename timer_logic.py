"""Логика таймера Pomodoro (без tkinter): режимы, обратный отсчёт, смена режимов."""

# Режимы: ключ -> (название, цвет)
MODES = {
    "work": ("Работа", "#e74c3c"),
    "short": ("Короткий перерыв", "#27ae60"),
    "long": ("Длинный перерыв", "#2980b9"),
}

# После скольких рабочих сессий наступает длинный перерыв
SESSIONS_BEFORE_LONG = 4


class PomodoroTimer:
    """Хранит текущий режим и оставшееся время в секундах."""

    def __init__(self, durations):
        self.durations = dict(durations)  # минуты по режимам
        self.mode = "work"
        self.work_done = 0                # завершённых рабочих сессий подряд
        self.remaining = self.durations[self.mode] * 60

    @property
    def mode_name(self):
        return MODES[self.mode][0]

    @property
    def color(self):
        return MODES[self.mode][1]

    def set_durations(self, durations):
        self.durations = dict(durations)

    def reset(self):
        """Сбрасывает время текущего режима к полной длительности."""
        self.remaining = self.durations[self.mode] * 60

    def tick(self):
        """Уменьшает время на секунду. Возвращает True, когда время вышло."""
        if self.remaining > 0:
            self.remaining -= 1
        return self.remaining == 0

    def next_mode(self, completed=True):
        """Переключает режим. completed=False - режим пропущен, сессия не засчитана."""
        if self.mode == "work":
            if completed:
                self.work_done += 1
            if completed and self.work_done % SESSIONS_BEFORE_LONG == 0:
                self.mode = "long"
            else:
                self.mode = "short"
        else:
            self.mode = "work"
        self.reset()

    def sessions_until_long(self):
        """Сколько рабочих сессий осталось до длинного перерыва."""
        return SESSIONS_BEFORE_LONG - self.work_done % SESSIONS_BEFORE_LONG

    def format_time(self):
        """Оставшееся время в формате MM:SS."""
        minutes, seconds = divmod(self.remaining, 60)
        return f"{minutes:02d}:{seconds:02d}"
