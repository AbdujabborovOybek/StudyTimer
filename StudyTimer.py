"""StudyTimer - таймер Pomodoro для учёбы со списком задач и статистикой.

Запуск: python StudyTimer.py
"""

import os
import tkinter as tk
from datetime import date

import icons
from sounds import SoundPlayer
from splash import show_splash
from storage import Storage, MIN_MINUTES, MAX_MINUTES, read_json, write_json
from timer_logic import PomodoroTimer, SESSIONS_BEFORE_LONG
from ui import (CanvasButton, Dialog, Panel, RingTimer, SettingsWindow, StatsWindow,
                TaskList, TextField, MODE_COLORS, INK, MUTED, mix, plural,
                setup_fonts, ui_font)


class StudyTimerApp:
    """Главное окно приложения.

    Слева - кольцо-таймер и кнопки управления, справа - белая панель задач,
    внизу - кнопки «Настройки» и «Статистика». Фон окна окрашен в оттенок
    текущего режима: работа - малиновый, короткий перерыв - бирюзовый,
    длинный перерыв - индиго.
    """

    WIDTH = 940
    HEIGHT = 620
    LEFT_W = 540            # ширина левой части с кольцом
    PANEL_W = 372           # ширина панели задач
    SOUND_FILE = "sound.json"   # здесь запоминается, выключен ли звук

    def __init__(self, root, storage=None, sound=True):
        """sound=False полностью выключает звук (для тестов и скриптов снимков)."""
        self.root = root
        self.storage = storage or Storage()
        saved = read_json(self._sound_path(), {})
        muted = isinstance(saved, dict) and saved.get("muted") is True
        self.sound = SoundPlayer(enabled=sound, muted=muted)
        self.timer = PomodoroTimer(self.storage.settings)
        self.running = False
        self.after_id = None          # идентификатор запланированного root.after
        self.current_task = None      # выбранная задача (словарь из storage.tasks)
        self.settings_window = None
        self.stats_window = None
        self.dialog = None            # открытый диалог (Dialog) или None
        self.tinted = []              # виджеты, фон которых меняется вместе с режимом

        setup_fonts(root)
        self._setup_window()
        self._build_header()
        body = self._tinted(tk.Frame(self.root))
        body.pack(fill="both", expand=True)
        self._build_timer_panel(body)
        self._build_tasks_panel(body)
        self._build_bottom_bar()

        self.refresh_tasks()
        self.update_display(animate=False)

    # ---------- построение интерфейса ----------

    def _tinted(self, widget):
        """Запоминает виджет, чтобы перекрашивать его фон при смене режима."""
        self.tinted.append(widget)
        return widget

    def _setup_window(self):
        """Заголовок, фиксированный размер и центрирование окна."""
        self.root.title("StudyTimer")
        self.root.resizable(False, False)
        x = (self.root.winfo_screenwidth() - self.WIDTH) // 2
        y = (self.root.winfo_screenheight() - self.HEIGHT) // 2
        self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{max(y - 20, 0)}")
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._tinted(self.root)

    def _build_header(self):
        """Знак и название приложения."""
        header = self._tinted(tk.Frame(self.root, height=64))
        header.pack(fill="x")
        header.pack_propagate(False)
        self.logo = self._tinted(tk.Canvas(header, width=30, height=30,
                                           highlightthickness=0, bd=0))
        self.logo.pack(side="left", padx=(30, 10), pady=(20, 0))
        title = self._tinted(tk.Label(header, text="StudyTimer", fg=INK,
                                      font=ui_font(18, "bold")))
        title.pack(side="left", pady=(20, 0))

    def _build_timer_panel(self, parent):
        """Левая часть: кольцо-таймер и три круглые кнопки под ним."""
        left = self._tinted(tk.Frame(parent, width=self.LEFT_W))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        self.ring = RingTimer(left, self.LEFT_W, 388, "#FFFFFF")
        self.ring.pack()

        controls = self._tinted(tk.Frame(left))
        controls.pack(pady=(8, 0))
        self.reset_button = CanvasButton(controls, self.reset, 56, 56, icon=icons.draw_reset,
                                         icon_size=26, style="soft")
        self.start_button = CanvasButton(controls, self.toggle, 84, 84, icon=icons.draw_play,
                                         icon_size=38, style="primary")
        self.skip_button = CanvasButton(controls, self.skip, 56, 56, icon=icons.draw_skip,
                                        icon_size=26, style="soft")
        self.reset_button.pack(side="left", padx=22)
        self.start_button.pack(side="left")
        self.skip_button.pack(side="left", padx=22)
        self.control_buttons = (self.reset_button, self.start_button, self.skip_button)

    def _build_tasks_panel(self, parent):
        """Правая белая панель: заголовок, поле ввода с кнопкой «+», список задач."""
        self.panel = Panel(parent, self.PANEL_W, 484, "#FFFFFF")
        self.panel.pack(side="left", anchor="n", pady=(2, 0))
        self.panel.create_text(24, 34, text="Задачи", anchor="w", fill=INK,
                               font=ui_font(17, "bold"))
        self.counter_id = self.panel.create_text(self.PANEL_W - 24, 36, anchor="e",
                                                 fill=MUTED, font=ui_font(12))

        self.task_field = TextField(self.panel, self.PANEL_W - 48 - 56, 46,
                                    placeholder="Новая задача", on_submit=self.add_task)
        self.panel.add(self.task_field, 24, 64)
        self.task_entry = self.task_field.entry
        self.add_button = CanvasButton(self.panel, self.add_task, 46, 46, icon=icons.draw_plus,
                                       icon_size=24, style="primary")
        self.panel.add(self.add_button, self.PANEL_W - 24, 64, anchor="ne")

        self.task_list = TaskList(self.panel, self.PANEL_W - 24, 6 * TaskList.ROW_H,
                                  on_select=self.select_task, on_check=self.check_task,
                                  on_delete=self.confirm_delete)
        self.panel.add(self.task_list, 12, 130)

    def _build_bottom_bar(self):
        """Кнопки открытия настроек и статистики и сводка за сегодня."""
        bar = self._tinted(tk.Frame(self.root, height=64))
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        self.settings_button = CanvasButton(bar, self.open_settings, 150, 42, text="Настройки",
                                            icon=icons.draw_gear, icon_size=20, style="ghost")
        self.stats_button = CanvasButton(bar, self.open_stats, 150, 42, text="Статистика",
                                         icon=icons.draw_bars, icon_size=20, style="ghost")
        self.settings_button.pack(side="left", padx=(18, 0))
        self.stats_button.pack(side="left", padx=(4, 0))
        self.mute_button = CanvasButton(bar, self.toggle_sound, 42, 42, icon=self._sound_icon(),
                                        icon_size=22, style="ghost")
        self.mute_button.pack(side="left", padx=(4, 0))
        self.summary_label = self._tinted(tk.Label(bar, fg=MUTED, font=ui_font(12)))
        self.summary_label.pack(side="right", padx=(0, 32))

    # ---------- цвета режима ----------

    def mode_colors(self):
        """(акцент, оттенок фона) текущего режима."""
        return MODE_COLORS[self.timer.mode]

    def _apply_theme(self):
        """Перекрашивает «комнату» в цвета текущего режима."""
        accent, tint = self.mode_colors()
        for widget in self.tinted:
            widget.config(bg=tint)
        self.panel.set_bg(tint)
        for button in self.control_buttons:
            button.set_colors(accent=accent, bg=tint)
        for button in (self.settings_button, self.stats_button, self.mute_button):
            button.set_colors(accent=accent, bg=tint)
        self.add_button.set_colors(accent=accent)
        self.task_field.set_accent(accent)
        self.logo.delete("all")
        icons.draw_logo(self.logo, 15, 15, 30, accent, mix(tint, accent, 0.25))

    # ---------- таймер ----------

    def start(self):
        """Запускает отсчёт (повторный вызов ничего не делает)."""
        if self.running:
            return
        self.running = True
        self.after_id = self.root.after(1000, self._tick)
        self.start_button.set_icon(icons.draw_pause)
        self.sound.play("click")

    def pause(self):
        """Останавливает отсчёт, оставшееся время сохраняется."""
        self.running = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.start_button.set_icon(icons.draw_play)

    def toggle(self):
        """Большая круглая кнопка: старт или пауза."""
        if self.running:
            self.pause()
            self.sound.play("click")
        else:
            self.start()

    def reset(self):
        """Останавливает таймер и возвращает полное время текущего режима."""
        self.pause()
        self.timer.reset()
        self.update_display()

    def skip(self):
        """Пропускает текущий режим без засчитывания сессии."""
        self.pause()
        self.timer.next_mode(completed=False)
        self.update_display()

    def _tick(self):
        """Вызывается раз в секунду через root.after."""
        self.after_id = None
        if self.timer.tick():
            self.finish_session()
            return
        self.update_display()
        self.after_id = self.root.after(1000, self._tick)

    def finish_session(self):
        """Завершает текущий режим: сохраняет результат, сигналит и переключает режим."""
        self.pause()
        if self.timer.mode == "work":
            self.storage.add_session(self.timer.durations["work"])
            if self.current_task is not None and not self.current_task["done"]:
                self.current_task["pomodoros"] += 1
                self.storage.save_tasks()
            title = "Сессия завершена"
            text = "Отличная работа! Пора немного отдохнуть."
        else:
            title = "Перерыв окончен"
            text = "Возвращаемся к работе."
        self.timer.next_mode(completed=True)
        self.update_display()
        self.refresh_tasks()
        if self.stats_window_alive():
            self.stats_window.refresh()
        self.sound.play("bell")
        self.notify(title, f"{text}\nСледующий режим: {self.timer.mode_name.lower()}.", "info")

    def update_display(self, animate=True):
        """Обновляет кольцо, время, название режима, точки цикла и цвета."""
        accent, tint = self.mode_colors()
        theme_changed = self.ring.accent != accent or not animate
        if theme_changed:
            self._apply_theme()
        total = self.timer.durations[self.timer.mode] * 60
        done = self.timer.work_done % SESSIONS_BEFORE_LONG
        if self.timer.mode == "long" and self.timer.work_done > 0:
            done = SESSIONS_BEFORE_LONG     # перед длинным перерывом все 4 точки закрашены
        self.ring.show(self.timer.remaining / total, self.timer.format_time(),
                       self.timer.mode_name, done, SESSIONS_BEFORE_LONG,
                       accent, tint, animate)
        if theme_changed:
            self.refresh_tasks()          # выделение в списке - оттенком нового режима

    def update_task_label(self):
        """Подпись «Сейчас: …» под кольцом."""
        if self.current_task is None or self.current_task["done"]:
            self.ring.set_caption("")
        else:
            self.ring.set_caption(self.current_task["name"])

    # ---------- задачи ----------

    def add_task(self, name=None):
        """Добавляет задачу. Если name не передан, берёт текст из поля ввода."""
        if name is None:
            name = self.task_entry.get()
        name = name.strip()
        if not name:
            self.notify("Пустая задача", "Впишите название задачи в поле ввода.", "warning")
            return False
        if any(t["name"].lower() == name.lower() and not t["done"] for t in self.storage.tasks):
            self.notify("Такая задача уже есть", f"«{name}» уже в списке и ещё не выполнена.",
                        "warning")
            return False
        self.storage.tasks.append({"name": name, "done": False, "pomodoros": 0})
        self.storage.save_tasks()
        self.sound.play("pop")
        self.task_entry.delete(0, "end")
        self.task_field.draw()
        self.refresh_tasks()
        return True

    def refresh_tasks(self):
        """Перерисовывает список задач, счётчик и сводку за сегодня."""
        accent, tint = self.mode_colors()
        selected = None
        if self.current_task in self.storage.tasks:
            selected = self.storage.tasks.index(self.current_task)
        self.task_list.set_tasks(self.storage.tasks, selected, accent, tint)
        active = sum(1 for t in self.storage.tasks if not t["done"])
        self.panel.itemconfigure(self.counter_id, text=f"{active} в работе" if active else "")
        today = date.today()
        count = self.storage.pomodoros_on(today)
        word = plural(count, "помидор", "помидора", "помидоров")
        self.summary_label.config(
            text=f"Сегодня {count} {word}, {self.storage.minutes_on(today)} мин фокуса")
        self.update_task_label()

    def select_task(self, index):
        """Выбирает задачу по номеру (удобно для скриптов и тестов)."""
        self.current_task = self.storage.tasks[index]
        self.refresh_tasks()

    def check_task(self, index):
        """Щелчок по кружку-флажку: выбрать задачу и отметить выполненной."""
        if not self.storage.tasks[index]["done"]:
            self.select_task(index)
            self.mark_done()

    def mark_done(self):
        """Отмечает выбранную задачу выполненной."""
        if self.current_task is None:
            self.notify("Задача не выбрана", "Сначала выберите задачу в списке.", "warning")
            return
        self.current_task["done"] = True
        self.storage.save_tasks()
        self.sound.play("tick")
        self.refresh_tasks()
        if self.stats_window_alive():
            self.stats_window.refresh()

    def confirm_delete(self, index):
        """Щелчок по корзине: выбрать задачу и спросить подтверждение."""
        self.select_task(index)
        name = self.current_task["name"]
        self.ask("Удалить задачу?", f"«{name}» исчезнет из списка вместе с помидорами.",
                 self.delete_task, yes_text="Удалить")

    def delete_task(self):
        """Удаляет выбранную задачу (сразу, без вопроса)."""
        if self.current_task is None:
            self.notify("Задача не выбрана", "Сначала выберите задачу в списке.", "warning")
            return
        self.storage.tasks.remove(self.current_task)
        self.current_task = None
        self.storage.save_tasks()
        self.sound.play("delete")
        self.refresh_tasks()

    # ---------- диалоги ----------

    def notify(self, title, text, kind="info"):
        """Сообщение с одной кнопкой «Понятно» (вместо стандартного окна сообщения)."""
        self._open_dialog(title, text, kind, [("Понятно", None, "primary")])

    def ask(self, title, text, on_yes, yes_text="Да", kind="danger"):
        """Вопрос с кнопками «Отмена» и yes_text; on_yes вызывается при согласии."""
        self._open_dialog(title, text, kind,
                          [("Отмена", None, "soft"), (yes_text, on_yes, "primary")])

    def _open_dialog(self, title, text, kind, buttons):
        if self.dialog is not None:
            self.dialog.close()
        if kind == "warning":
            self.sound.play("warning")
        self.root.focus_set()          # чтобы нажатия клавиш не попадали в поле ввода
        accent, tint = self.mode_colors()
        self.dialog = Dialog(self, self.root, title, text, kind, buttons, accent, tint)

    # ---------- звук ----------

    def _sound_path(self):
        return os.path.join(self.storage.base_dir, self.SOUND_FILE)

    def _sound_icon(self):
        return icons.draw_speaker_off if self.sound.muted else icons.draw_speaker

    def toggle_sound(self):
        """Кнопка с динамиком: выключает или включает звук и запоминает выбор."""
        self.sound.muted = not self.sound.muted
        write_json(self._sound_path(), {"muted": self.sound.muted})
        self.mute_button.set_icon(self._sound_icon())
        self.sound.play("click")

    # ---------- окна ----------

    def stats_window_alive(self):
        return self.stats_window is not None and self.stats_window.winfo_exists()

    def open_settings(self):
        """Открывает окно настроек (одно на всё приложение)."""
        if self.settings_window is not None and self.settings_window.winfo_exists():
            self.settings_window.lift()
            return
        self.settings_window = SettingsWindow(self, MIN_MINUTES, MAX_MINUTES)

    def open_stats(self):
        """Открывает окно статистики."""
        if self.stats_window_alive():
            self.stats_window.refresh()
            self.stats_window.lift()
            return
        self.stats_window = StatsWindow(self)

    def apply_settings(self, values):
        """Применяет и сохраняет новые длительности режимов."""
        self.storage.settings.update(values)
        self.storage.save_settings()
        self.timer.set_durations(self.storage.settings)
        if not self.running:
            self.timer.reset()
        self.update_display()

    def on_close(self):
        self.pause()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = StudyTimerApp(root)
    # заставка показывается только при обычном запуске, тесты её не видят
    show_splash(root, on_done=lambda: None, player=app.sound)
    root.mainloop()
