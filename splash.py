"""Анимированная заставка StudyTimer.

Кольцо рисует само себя от 0 до 360 градусов, деления появляются одно
за другим, затем проявляется название программы. В конце всё мягко
растворяется в цвет фона, и открывается главное окно.
Щелчок мышью или любая клавиша пропускают заставку.
"""

import time
import tkinter as tk

from icons import arc_points
from ui import INK, MUTED, MODE_COLORS, mix, ui_font

DURATION = 2.2          # длительность заставки, секунды
FRAME_MS = 16           # около 60 кадров в секунду


def ease(t):
    """Плавный разгон и торможение (t от 0 до 1)."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def phase(t, start, end):
    """Доля прохождения отрезка времени [start, end] в момент t (от 0 до 1)."""
    return max(0.0, min(1.0, (t - start) / (end - start)))


class Splash(tk.Canvas):
    """Холст заставки поверх главного окна. Кадр рисует draw_frame(t)."""

    def __init__(self, root, on_done):
        self.accent, self.tint = MODE_COLORS["work"]
        super().__init__(root, bg=self.tint, highlightthickness=0, bd=0, cursor="hand2")
        self.root = root
        self.on_done = on_done
        self.start_time = None
        self.after_id = None
        self.done = False
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.bind("<Button-1>", lambda e: self.finish())
        root.bind_all("<Key>", lambda e: self.finish())

    def start(self):
        """Запускает анимацию по таймеру root.after."""
        self.start_time = time.time()
        self._next_frame()

    def _next_frame(self):
        t = time.time() - self.start_time
        if t >= DURATION:
            self.finish()
            return
        self.draw_frame(t)
        self.after_id = self.after(FRAME_MS, self._next_frame)

    def draw_frame(self, t):
        """Рисует кадр в момент t секунд от начала заставки."""
        self.delete("all")
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        cx, cy, r = w / 2, h / 2 - 40, 110
        fade_out = ease(phase(t, 1.75, DURATION))      # общее растворение в конце

        def color(c, visible=1.0):
            """Цвет с учётом проявления (visible) и общего растворения."""
            return mix(self.tint, c, visible * (1 - fade_out))

        # деления появляются по очереди за первые 0.9 с
        for i in range(60):
            appear = phase(t, i / 60 * 0.9, i / 60 * 0.9 + 0.15)
            if appear == 0:
                continue
            major = i % 5 == 0
            r1, r2 = r + (16 if major else 19), r + (28 if major else 24)
            x1, y1 = arc_points(cx, cy, r1, i * 6, i * 6, 1)[:2]
            x2, y2 = arc_points(cx, cy, r2, i * 6, i * 6, 1)[:2]
            tick = mix(self.accent, self.tint, 0.15 if major else 0.45)
            self.create_line(x1, y1, x2, y2, fill=color(tick, appear),
                             width=3 if major else 2, capstyle="round")

        # кольцо рисует само себя от 0 до 360 градусов
        sweep = ease(phase(t, 0.0, 1.1)) * 360
        self.create_oval(cx - r, cy - r, cx + r, cy + r, width=14,
                         outline=color(mix(self.tint, self.accent, 0.13)))
        ring = color(self.accent)
        if sweep >= 359.5:
            self.create_oval(cx - r, cy - r, cx + r, cy + r, outline=ring, width=14)
        elif sweep > 1:
            self.create_arc(cx - r, cy - r, cx + r, cy + r, start=90, extent=-sweep,
                            style="arc", outline=ring, width=14)
            for angle in (0, sweep):                   # скруглённые концы дуги
                x, y = arc_points(cx, cy, r, angle, angle, 1)[:2]
                self.create_oval(x - 7, y - 7, x + 7, y + 7, fill=ring, outline="")

        # название и подпись проявляются после кольца
        title = ease(phase(t, 0.7, 1.3))
        subtitle = ease(phase(t, 0.9, 1.5))
        self.create_text(cx, cy + r + 62, text="StudyTimer", fill=color(INK, title),
                         font=ui_font(30, "bold"))
        self.create_text(cx, cy + r + 98, text="Помидорный таймер для учёбы",
                         fill=color(MUTED, subtitle), font=ui_font(14))

    def finish(self):
        """Завершает заставку (по времени, щелчку или клавише)."""
        if self.done:
            return
        self.done = True
        if self.after_id is not None:
            self.after_cancel(self.after_id)
        self.root.unbind_all("<Key>")
        self.destroy()
        self.on_done()


def show_splash(root, on_done, player=None):
    """Показывает заставку в окне root; по окончании вызывает on_done()."""
    splash = Splash(root, on_done)
    if player is not None:
        player.play("splash")
    splash.start()
    return splash
