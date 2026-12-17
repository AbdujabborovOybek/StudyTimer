"""Собственные элементы интерфейса StudyTimer, нарисованные на Canvas.

Здесь нет стандартных кнопок, списков и окон сообщений: всё рисуется
примитивами холста. Классы:
    CanvasButton   - кнопка (заливка, иконка, текст, 4 состояния);
    Panel          - белая панель со скруглёнными углами;
    TextField      - поле ввода: скруглённая рамка + Entry внутри;
    RingTimer      - кольцо-таймер с делениями, цифрами и точками цикла;
    TaskList       - список задач с флажками, помидорами и прокруткой;
    Stepper        - счётчик [-] 25 мин [+];
    Dialog         - модальное окно поверх главного (вместо стандартных окон сообщений);
    WindowHeader   - шапка дополнительных окон;
    SettingsWindow, StatsWindow - дополнительные окна.
"""

import time
import tkinter as tk
import tkinter.font as tkfont
from datetime import date

import icons
from icons import arc_points

# ---------- палитра ----------

INK = "#22223B"        # основной текст
MUTED = "#6C6F86"      # второстепенный текст
SURFACE = "#FFFFFF"    # белые панели
HOVER = "#F3F3F7"      # подсветка строки при наведении
FIELD = "#F3F3F7"      # фон поля ввода

# Режим -> (акцентный цвет, светлый оттенок для фона окна)
MODE_COLORS = {
    "work": ("#D7263D", "#FCE8EB"),
    "short": ("#1B998B", "#E2F4F1"),
    "long": ("#3F51B5", "#E8EAF6"),
}

WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")

# Семейства шрифтов; настоящие значения выбирает setup_fonts() после создания окна
FONTS = {"ui": "Helvetica", "digits": "Helvetica"}


# ---------- вспомогательные функции ----------

def pick_font(root, families):
    """Возвращает первое семейство из списка, которое установлено в системе."""
    installed = set(tkfont.families(root))
    for family in families:
        if family in installed:
            return family
    return families[-1]


def setup_fonts(root):
    """Выбирает шрифты: Avenir Next / Segoe UI для текста, DIN Alternate / Bahnschrift для цифр."""
    FONTS["ui"] = pick_font(root, ["Avenir Next", "Segoe UI", "Helvetica"])
    FONTS["digits"] = pick_font(root, ["DIN Alternate", "Bahnschrift", "Helvetica"])


def ui_font(size, weight="normal"):
    return (FONTS["ui"], size, weight)


def digits_font(size):
    return (FONTS["digits"], size, "bold")


def mix(color1, color2, k):
    """Смешивает два цвета '#rrggbb': k=0 - первый цвет, k=1 - второй."""
    r1, g1, b1 = (int(color1[i:i + 2], 16) for i in (1, 3, 5))
    r2, g2, b2 = (int(color2[i:i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(round(r1 + (r2 - r1) * k),
                                        round(g1 + (g2 - g1) * k),
                                        round(b1 + (b2 - b1) * k))


def round_rect(canvas, x1, y1, x2, y2, r, fill, outline="", width=1, tags=()):
    """Прямоугольник со скруглёнными углами радиуса r.

    Рисуется прямоугольник, уменьшенный на r со всех сторон, с толстым
    контуром ширины 2r и скруглёнными стыками (joinstyle="round"): стыки
    контура и дают ровные скругления. Контуры Tk сглаживает, а края залитых
    многоугольников на macOS - нет, поэтому так углы выходят без «ступенек».
    Рамка (outline) - это такая же фигура цвета рамки, а поверх неё -
    фигура поменьше цвета заливки.
    """
    if outline and outline != fill:
        _round_shape(canvas, x1, y1, x2, y2, r, outline, tags)
        x1, y1, x2, y2 = x1 + width, y1 + width, x2 - width, y2 - width
        r = max(0, r - width)
    _round_shape(canvas, x1, y1, x2, y2, r, fill, tags)


def _round_shape(canvas, x1, y1, x2, y2, r, color, tags):
    """Скруглённый прямоугольник одного цвета."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    if r < 1:
        canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="", tags=tags)
        return
    canvas.create_polygon(x1 + r, y1 + r, x2 - r, y1 + r, x2 - r, y2 - r, x1 + r, y2 - r,
                          fill=color, outline=color, width=2 * r, joinstyle="round", tags=tags)


def fit_text(font, text, max_width):
    """Обрезает текст с многоточием, чтобы он поместился в max_width пикселей."""
    if font.measure(text) <= max_width:
        return text
    while text and font.measure(text + "…") > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


def plural(n, one, few, many):
    """Русское склонение: 1 помидор, 2 помидора, 5 помидоров."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def center_over(window, parent, width, height):
    """Ставит окно размером width x height по центру родительского окна."""
    parent.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
    window.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")


# ---------- кнопка ----------

class CanvasButton(tk.Canvas):
    """Кнопка на холсте с состояниями: обычное, наведение, нажатие, выключена.

    style: "primary" - заливка акцентным цветом, белая иконка;
           "soft"    - белая кнопка с тёмной иконкой;
           "ghost"   - без заливки, подсвечивается только при наведении.
    Если ширина равна высоте, кнопка круглая, иначе - «таблетка».
    """

    def __init__(self, parent, command, width, height, text="", icon=None,
                 icon_size=None, style="soft", accent=INK, bg=SURFACE, font_size=12):
        font = tkfont.Font(root=parent, family=FONTS["ui"], size=font_size, weight="bold")
        icon_size = icon_size or round(height * 0.42)
        if text:
            # кнопка не бывает уже своего содержимого: текст никогда не обрезается
            content = font.measure(text) + (icon_size + 9 if icon else 0)
            width = max(width, content + 36)
        super().__init__(parent, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.command = command
        self.w, self.h = width, height
        self.text = text
        self.icon = icon
        self.icon_size = icon_size
        self.style = style
        self.accent = accent
        self.bg_color = bg
        self.font = font
        self.hover = False
        self.pressed = False
        self.enabled = True
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.draw()

    def _colors(self):
        """Возвращает (заливка, цвет иконки и текста) для текущего состояния."""
        if self.style == "primary":
            if not self.enabled:
                return mix(self.accent, self.bg_color, 0.6), SURFACE
            if self.pressed:
                return mix(self.accent, INK, 0.3), SURFACE
            if self.hover:
                return mix(self.accent, INK, 0.15), SURFACE
            return self.accent, SURFACE
        if self.style == "soft":
            if not self.enabled:
                return SURFACE, mix(MUTED, SURFACE, 0.5)
            if self.pressed:
                return mix(self._soft_fill(), self.accent, 0.2), self.accent
            if self.hover:
                return mix(self._soft_fill(), self.accent, 0.1), self.accent
            return self._soft_fill(), INK
        # ghost: заливка появляется только при наведении
        if not self.enabled:
            return self.bg_color, mix(MUTED, self.bg_color, 0.5)
        if self.pressed:
            return mix(self.bg_color, self.accent, 0.2), self.accent
        if self.hover:
            return mix(self.bg_color, self.accent, 0.1), self.accent
        return self.bg_color, INK

    def _soft_fill(self):
        """Белая кнопка на белом фоне была бы не видна - тогда она светло-серая."""
        return FIELD if self.bg_color == SURFACE else SURFACE

    def draw(self):
        self.delete("all")
        fill, fg = self._colors()
        shift = 1 if self.pressed else 0       # при нажатии содержимое чуть «проседает»
        if self.w == self.h:
            self.create_oval(1, 1, self.w - 1, self.h - 1, fill=fill, outline="")
        else:
            round_rect(self, 1, 1, self.w - 1, self.h - 1, self.h / 2, fill=fill, outline="")

        text_w = self.font.measure(self.text) if self.text else 0
        gap = 9 if self.text and self.icon else 0
        icon_w = self.icon_size if self.icon else 0
        x = (self.w - (icon_w + gap + text_w)) / 2
        cy = self.h / 2 + shift
        if self.icon:
            self.icon(self, x + icon_w / 2, cy, self.icon_size, fg)
        if self.text:
            self.create_text(x + icon_w + gap, cy, text=self.text, anchor="w",
                             font=self.font, fill=fg)

    def _on_enter(self, event):
        self.hover = True
        self.draw()

    def _on_leave(self, event):
        self.hover = False
        self.pressed = False
        self.draw()

    def _on_press(self, event):
        if self.enabled:
            self.pressed = True
            self.draw()

    def _on_release(self, event):
        was_pressed = self.pressed
        self.pressed = False
        self.draw()
        if was_pressed and self.hover and self.enabled:
            self.command()

    def invoke(self):
        """Нажатие из кода (для тестов)."""
        if self.enabled:
            self.command()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.config(cursor="hand2" if enabled else "arrow")
        self.draw()

    def set_icon(self, icon):
        self.icon = icon
        self.draw()

    def set_colors(self, accent=None, bg=None):
        """Меняет акцентный цвет и/или цвет фона под кнопкой."""
        if accent is not None:
            self.accent = accent
        if bg is not None:
            self.bg_color = bg
            self.config(bg=bg)
        self.draw()


# ---------- панель ----------

class Panel(tk.Canvas):
    """Белая панель со скруглёнными углами. Дочерние виджеты кладутся через add()."""

    RADIUS = 14

    def __init__(self, parent, width, height, bg):
        super().__init__(parent, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0)
        self.w, self.h = width, height
        round_rect(self, 0, 0, width, height, self.RADIUS, fill=SURFACE, outline="")

    def add(self, widget, x, y, anchor="nw"):
        self.create_window(x, y, window=widget, anchor=anchor)

    def set_bg(self, bg):
        """Цвет за скруглёнными углами должен совпадать с фоном окна."""
        self.config(bg=bg)


# ---------- поле ввода ----------

class TextField(tk.Canvas):
    """Скруглённое поле ввода. Внутри - голый Entry, рамку и подсказку рисует холст.

    Подсказка рисуется на холсте, а не вставляется в Entry,
    поэтому entry.get() возвращает только то, что ввёл пользователь.
    """

    def __init__(self, parent, width, height=44, placeholder="", on_submit=None):
        super().__init__(parent, width=width, height=height, bg=SURFACE,
                         highlightthickness=0, bd=0, cursor="xterm")
        self.w, self.h = width, height
        self.placeholder = placeholder
        self.accent = INK
        self.on_submit = on_submit
        self.entry = tk.Entry(self, relief="flat", bd=0, highlightthickness=0,
                              bg=FIELD, fg=INK, insertbackground=INK,
                              selectbackground="#D6D8E6", selectforeground=INK,
                              font=ui_font(13))
        self.window = self.create_window(16, height / 2, anchor="w", window=self.entry,
                                         width=width - 32)
        self.entry.bind("<FocusIn>", lambda e: self.draw())
        self.entry.bind("<FocusOut>", lambda e: self.draw())
        self.entry.bind("<KeyRelease>", lambda e: self.draw())
        self.entry.bind("<Return>", self._submit)
        self.entry.bind("<KP_Enter>", self._submit)
        self.bind("<Button-1>", lambda e: self.focus_entry())
        self.draw()

    def focus_entry(self):
        self.itemconfigure(self.window, state="normal")
        self.entry.focus_set()

    def _submit(self, event):
        if self.on_submit:
            self.on_submit()
        return "break"

    def draw(self):
        self.delete("frame")
        focused = self.focus_get() is self.entry
        fill = SURFACE if focused else FIELD
        outline = self.accent if focused else FIELD
        round_rect(self, 2, 2, self.w - 2, self.h - 2, 12, fill=fill, outline=outline,
                   width=2, tags="frame")
        self.entry.config(bg=fill)
        if not focused and not self.entry.get():
            # пустое поле без фокуса: прячем Entry и показываем подсказку
            self.itemconfigure(self.window, state="hidden")
            self.create_text(16, self.h / 2, anchor="w", text=self.placeholder,
                             fill=mix(MUTED, SURFACE, 0.2), font=ui_font(13), tags="frame")
        else:
            self.itemconfigure(self.window, state="normal")

    def set_accent(self, accent):
        self.accent = accent
        self.draw()


# ---------- кольцо-таймер ----------

class RingTimer(tk.Canvas):
    """Главный элемент окна: кольцо, которое плавно убывает, 60 делений и цифры.

    Единственная анимация приложения: при каждом изменении времени дуга
    не прыгает, а за ANIM_MS миллисекунд плавно доезжает до нового значения.
    """

    RADIUS = 138        # радиус средней линии кольца
    STROKE = 18         # толщина кольца
    ANIM_MS = 450
    FRAME_MS = 16

    def __init__(self, parent, width, height, bg):
        super().__init__(parent, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0)
        self.w, self.h = width, height
        self.cx, self.cy = width / 2, 182
        self.caption_font = tkfont.Font(root=self, family=FONTS["ui"], size=13)
        self.caption_bold = tkfont.Font(root=self, family=FONTS["ui"], size=13, weight="bold")
        # что показывать
        self.accent, self.tint = MODE_COLORS["work"]
        self.time_text = "25:00"
        self.mode_name = ""
        self.cycles_done = 0
        self.cycles_total = 4
        self.caption = ""
        # анимация дуги
        self.shown = 1.0          # доля, которая нарисована сейчас
        self.anim_from = 1.0
        self.anim_to = 1.0
        self.anim_start = 0.0
        self.anim_id = None
        self.bind("<Destroy>", self._on_destroy)

    def show(self, fraction, time_text, mode_name, cycles_done, cycles_total,
             accent, tint, animate=True):
        """Задаёт новое состояние таймера. fraction - доля оставшегося времени (0..1)."""
        self.time_text = time_text
        self.mode_name = mode_name
        self.cycles_done = cycles_done
        self.cycles_total = cycles_total
        self.accent, self.tint = accent, tint
        self.config(bg=tint)
        fraction = max(0.0, min(1.0, fraction))
        if animate and abs(fraction - self.shown) > 0.0001:
            self.anim_from = self.shown
            self.anim_to = fraction
            self.anim_start = time.time()
            if self.anim_id is None:
                self._animate()
        else:
            self._stop_animation()
            self.shown = fraction
            self.draw()

    def set_caption(self, caption):
        """Подпись под кольцом: название текущей задачи или пустая строка."""
        self.caption = caption
        self.draw()

    def _animate(self):
        """Один кадр анимации: плавное замедление к целевому значению (ease-out)."""
        t = min(1.0, (time.time() - self.anim_start) * 1000 / self.ANIM_MS)
        k = 1 - (1 - t) ** 3
        self.shown = self.anim_from + (self.anim_to - self.anim_from) * k
        self.draw()
        if t < 1.0:
            self.anim_id = self.after(self.FRAME_MS, self._animate)
        else:
            self.anim_id = None

    def _stop_animation(self):
        if self.anim_id is not None:
            self.after_cancel(self.anim_id)
            self.anim_id = None

    def _on_destroy(self, event):
        if event.widget is self:
            self._stop_animation()

    def draw(self):
        self.delete("all")
        cx, cy, r = self.cx, self.cy, self.RADIUS

        # 60 делений: в оставшейся части - цвета режима, в прошедшей - серые
        for i in range(60):
            major = i % 5 == 0
            r1 = r + (20 if major else 23)
            r2 = r + (33 if major else 29)
            if i / 60 < self.shown - 0.0001:
                color = mix(self.accent, self.tint, 0.15 if major else 0.45)
            else:
                color = mix(self.tint, INK, 0.25 if major else 0.15)
            x1, y1 = arc_points(cx, cy, r1, i * 6, i * 6, 1)[:2]
            x2, y2 = arc_points(cx, cy, r2, i * 6, i * 6, 1)[:2]
            self.create_line(x1, y1, x2, y2, fill=color, width=3 if major else 2, capstyle="round")

        # дорожка кольца и дуга оставшегося времени
        track = mix(self.tint, self.accent, 0.13)
        self.create_oval(cx - r, cy - r, cx + r, cy + r, outline=track, width=self.STROKE)
        if self.shown >= 0.999:
            self.create_oval(cx - r, cy - r, cx + r, cy + r, outline=self.accent, width=self.STROKE)
        elif self.shown > 0.002:
            end = 360 * self.shown
            # дуга от «12 часов» по часовой стрелке (в Tk углы против часовой, поэтому минус)
            self.create_arc(cx - r, cy - r, cx + r, cy + r, start=90, extent=-end,
                            style="arc", outline=self.accent, width=self.STROKE)
            # дуга не умеет скруглять концы - ставим на них круги толщиной с кольцо
            half = self.STROKE / 2
            for angle in (0, end):
                x, y = arc_points(cx, cy, r, angle, angle, 1)[:2]
                self.create_oval(x - half, y - half, x + half, y + half,
                                 fill=self.accent, outline="")
            # белая «головка» на конце дуги
            hx, hy = arc_points(cx, cy, r, end, end, 1)[:2]
            self.create_oval(hx - 4, hy - 4, hx + 4, hy + 4, fill=SURFACE, outline="")

        # цифры, название режима и точки цикла (закрашенная = рабочая сессия сделана)
        self.create_text(cx, cy - 12, text=self.time_text, fill=INK, font=digits_font(66))
        self.create_text(cx, cy + 42, text=self.mode_name, fill=self.accent,
                         font=ui_font(14, "bold"))
        gap = 18
        x0 = cx - gap * (self.cycles_total - 1) / 2
        dot_y = cy + 74
        for i in range(self.cycles_total):
            x = x0 + i * gap
            if i < self.cycles_done:
                self.create_oval(x - 5, dot_y - 5, x + 5, dot_y + 5, fill=self.accent, outline="")
            else:
                self.create_oval(x - 4, dot_y - 4, x + 4, dot_y + 4,
                                 outline=mix(self.accent, self.tint, 0.45), width=2)

        self._draw_caption()

    def _draw_caption(self):
        """«Сейчас: <задача>» под кольцом, длинное название обрезается."""
        y = self.h - 14
        if not self.caption:
            self.create_text(self.cx, y, text="Выберите задачу в списке справа",
                             fill=MUTED, font=self.caption_font)
            return
        prefix = "Сейчас:  "
        prefix_w = self.caption_font.measure(prefix)
        name = fit_text(self.caption_bold, self.caption, self.w - 80 - prefix_w)
        total = prefix_w + self.caption_bold.measure(name)
        x = self.cx - total / 2
        self.create_text(x, y, text=prefix, anchor="w", fill=MUTED, font=self.caption_font)
        self.create_text(x + prefix_w, y, text=name, anchor="w", fill=INK, font=self.caption_bold)


# ---------- список задач ----------

class TaskList(tk.Canvas):
    """Список задач, нарисованный на холсте.

    Строка: круглый флажок, название (зачёркнуто у выполненных), помидоры точками,
    корзина у выбранной или наведённой строки. Прокрутка колёсиком мыши,
    справа - тонкий индикатор прокрутки. Смещение прокрутки хранится в self.offset.
    """

    ROW_H = 56
    DOTS_MAX = 5

    def __init__(self, parent, width, height, on_select, on_check, on_delete):
        super().__init__(parent, width=width, height=height, bg=SURFACE,
                         highlightthickness=0, bd=0)
        self.w, self.h = width, height
        self.on_select, self.on_check, self.on_delete = on_select, on_check, on_delete
        self.tasks = []
        self.selected = None
        self.hover = None          # номер строки под мышью
        self.hover_zone = None     # "check", "trash" или "row"
        self.offset = 0
        self.accent, self.tint = MODE_COLORS["work"]
        self.font = tkfont.Font(root=self, family=FONTS["ui"], size=13)
        self.font_done = tkfont.Font(root=self, family=FONTS["ui"], size=13, overstrike=True)
        self.small = tkfont.Font(root=self, family=FONTS["ui"], size=10, weight="bold")
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._bind_wheel)

    def set_tasks(self, tasks, selected, accent, tint):
        """Задаёт задачи, номер выбранной (или None) и цвета режима, перерисовывает."""
        self.tasks = tasks
        self.selected = selected
        self.accent, self.tint = accent, tint
        self.offset = max(0, min(self.offset, self._max_offset()))
        self.draw()

    # --- прокрутка ---

    def _max_offset(self):
        visible = self.h // self.ROW_H            # сколько строк видно целиком
        return max(0, (len(self.tasks) - visible) * self.ROW_H)

    def scroll(self, pixels):
        """Прокрутка; смещение округляется до целой строки, чтобы строки не обрезались."""
        offset = max(0, min(self.offset + pixels, self._max_offset()))
        self.offset = round(offset / self.ROW_H) * self.ROW_H
        self.draw()

    def _bind_wheel(self, event):
        # колёсико ловим, только пока мышь над списком
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Button-4>", lambda e: self.scroll(-self.ROW_H))
        self.bind_all("<Button-5>", lambda e: self.scroll(self.ROW_H))

    def _on_wheel(self, event):
        # на разных системах delta разного размера, поэтому берём только знак
        if event.delta > 0:
            self.scroll(-self.ROW_H)
        elif event.delta < 0:
            self.scroll(self.ROW_H)

    # --- мышь ---

    def _row_at(self, y):
        index = int((y + self.offset) // self.ROW_H)
        if 0 <= index < len(self.tasks):
            return index
        return None

    def _zone_at(self, x, index):
        if x < 48:
            return "check"
        if x > self.w - 50 and index in (self.hover, self.selected):
            return "trash"
        return "row"

    def _on_motion(self, event):
        index = self._row_at(event.y)
        zone = self._zone_at(event.x, index) if index is not None else None
        if index != self.hover or zone != self.hover_zone:
            self.hover, self.hover_zone = index, zone
            self.config(cursor="hand2" if index is not None else "arrow")
            self.draw()

    def _on_leave(self, event):
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        self.hover = self.hover_zone = None
        self.draw()

    def _on_click(self, event):
        index = self._row_at(event.y)
        if index is None:
            return
        zone = self._zone_at(event.x, index)
        if zone == "check":
            self.on_check(index)
        elif zone == "trash":
            self.on_delete(index)
        else:
            self.on_select(index)

    # --- рисование ---

    def draw(self):
        self.delete("all")
        if not self.tasks:
            self._draw_empty()
            return
        for i, task in enumerate(self.tasks):
            top = i * self.ROW_H - self.offset
            if top + self.ROW_H < 0 or top > self.h:
                continue
            self._draw_row(i, task, top)
        self._draw_scrollbar()

    def _draw_empty(self):
        cx, cy = self.w / 2, self.h / 2 - 40
        self.create_oval(cx - 36, cy - 36, cx + 36, cy + 36, fill=self.tint, outline="")
        icons.draw_empty_list(self, cx, cy, 34, self.accent)
        self.create_text(cx, cy + 62, text="Список пока пуст", fill=INK,
                         font=ui_font(14, "bold"))
        self.create_text(cx, cy + 96, text="Впишите задачу в поле выше\nи нажмите Enter",
                         fill=MUTED, font=ui_font(12), justify="center")

    def _draw_row(self, i, task, top):
        cy = top + self.ROW_H / 2
        selected = i == self.selected
        hovered = i == self.hover
        if selected:
            round_rect(self, 4, top + 3, self.w - 12, top + self.ROW_H - 3, 12,
                       fill=self.tint, outline="")
        elif hovered:
            round_rect(self, 4, top + 3, self.w - 12, top + self.ROW_H - 3, 12,
                       fill=HOVER, outline="")

        # круглый флажок
        x = 26
        check_hot = hovered and self.hover_zone == "check"
        if task["done"]:
            self.create_oval(x - 11, cy - 11, x + 11, cy + 11, fill=MUTED, outline="")
            icons.draw_check(self, x, cy, 16, SURFACE)
        else:
            ring = self.accent if check_hot else mix(MUTED, SURFACE, 0.45)
            self.create_oval(x - 10, cy - 10, x + 10, cy + 10, outline=ring, width=2)
            if check_hot:
                icons.draw_check(self, x, cy, 14, self.accent)

        # помидоры точками справа (место под корзину оставлено всегда)
        right = self.w - 58
        count = task["pomodoros"]
        dot_color = mix(MUTED, SURFACE, 0.4) if task["done"] else self.accent
        dots_w = 0
        if 0 < count <= self.DOTS_MAX:
            for k in range(count):
                dx = right - k * 10
                self.create_oval(dx - 3.5, cy - 3.5, dx + 3.5, cy + 3.5, fill=dot_color, outline="")
            dots_w = count * 10 + 8
        elif count > self.DOTS_MAX:
            self.create_oval(right - 3.5, cy - 3.5, right + 3.5, cy + 3.5, fill=dot_color, outline="")
            self.create_text(right - 9, cy, text=str(count), anchor="e",
                             fill=dot_color, font=self.small)
            dots_w = 18 + self.small.measure(str(count))

        # название
        font = self.font_done if task["done"] else self.font
        color = MUTED if task["done"] else INK
        name = fit_text(font, task["name"], right - dots_w - 50)
        self.create_text(48, cy, text=name, anchor="w", fill=color, font=font)

        # корзина у выбранной или наведённой строки
        if selected or hovered:
            tx = self.w - 32
            trash_hot = hovered and self.hover_zone == "trash"
            if trash_hot:
                self.create_oval(tx - 15, cy - 15, tx + 15, cy + 15,
                                 fill=mix(SURFACE, self.accent, 0.14), outline="")
            icons.draw_trash(self, tx, cy, 17, self.accent if trash_hot else MUTED)

    def _draw_scrollbar(self):
        if self._max_offset() == 0:
            return
        content = self._max_offset() + self.h
        length = max(30, self.h * self.h / content)
        y = (self.h - length) * self.offset / self._max_offset()
        round_rect(self, self.w - 5, y + 2, self.w - 1, y + length - 2, 2,
                   fill=mix(SURFACE, INK, 0.22), outline="")


# ---------- счётчик ----------

class Stepper(tk.Canvas):
    """Счётчик [-] 25 мин [+]. Удержание кнопки повторяет шаг.

    Значение всегда в пределах minimum..maximum, на границе кнопка выключается.
    """

    def __init__(self, parent, value, minimum, maximum, accent, unit="мин", width=184, height=44):
        super().__init__(parent, width=width, height=height, bg=SURFACE,
                         highlightthickness=0, bd=0)
        self.w, self.h = width, height
        self.value = value
        self.minimum, self.maximum = minimum, maximum
        self.accent = accent
        self.unit = unit
        self.hover = None          # "minus" или "plus"
        self.pressed = None
        self.repeat_id = None
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.draw()

    def set(self, value):
        self.value = max(self.minimum, min(self.maximum, value))
        self.draw()

    def step(self, delta):
        self.set(self.value + delta)

    def _enabled(self, part):
        if part == "minus":
            return self.value > self.minimum
        return self.value < self.maximum

    def _part_at(self, x):
        if x < self.h:
            return "minus"
        if x > self.w - self.h:
            return "plus"
        return None

    def _on_motion(self, event):
        part = self._part_at(event.x)
        if part != self.hover:
            self.hover = part
            self.config(cursor="hand2" if part and self._enabled(part) else "arrow")
            self.draw()

    def _on_leave(self, event):
        self.hover = None
        self._on_release(event)

    def _on_press(self, event):
        part = self._part_at(event.x)
        if part and self._enabled(part):
            self.pressed = part
            self._repeat(400)

    def _repeat(self, delay):
        """Шаг и повтор, пока кнопка удерживается."""
        self.step(-1 if self.pressed == "minus" else 1)
        self.repeat_id = self.after(delay, self._repeat, 60)

    def _on_release(self, event):
        if self.repeat_id is not None:
            self.after_cancel(self.repeat_id)
            self.repeat_id = None
        self.pressed = None
        self.draw()

    def draw(self):
        self.delete("all")
        r = self.h / 2 - 2
        cy = self.h / 2
        for part, cx, icon in (("minus", self.h / 2, icons.draw_minus),
                               ("plus", self.w - self.h / 2, icons.draw_plus)):
            if not self._enabled(part):
                fill, fg = mix(SURFACE, INK, 0.04), mix(MUTED, SURFACE, 0.55)
            elif self.pressed == part:
                fill, fg = mix(SURFACE, self.accent, 0.3), self.accent
            elif self.hover == part:
                fill, fg = mix(SURFACE, self.accent, 0.18), self.accent
            else:
                fill, fg = mix(SURFACE, self.accent, 0.09), self.accent
            self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill, outline="")
            icon(self, cx, cy + (1 if self.pressed == part else 0), 20, fg)
        mid = self.w / 2
        self.create_text(mid + 2, cy, text=str(self.value), anchor="e",
                         fill=INK, font=digits_font(22))
        self.create_text(mid + 6, cy + 2, text=self.unit, anchor="w",
                         fill=MUTED, font=ui_font(11))


# ---------- диалог ----------

class Dialog(tk.Canvas):
    """Модальное окно внутри главного окна (замена стандартных окон сообщений).

    Затемнённый слой закрывает всё окно, по центру - карточка с иконкой,
    заголовком, текстом и кнопками. Диалог не блокирует программу:
    по нажатию кнопки вызывается её функция.
    buttons - список (надпись, функция или None, стиль кнопки).
    Для скриптов: press(i), confirm() - последняя кнопка, cancel() - первая.
    Esc = cancel(), Enter = confirm().
    """

    CARD_W = 380

    def __init__(self, owner, host, title, text, kind, buttons, accent, tint):
        if kind == "danger":                       # удаление - всегда малиновым
            accent, tint = MODE_COLORS["work"]
        super().__init__(host, bg=mix(mix(INK, accent, 0.25), tint, 0.3), highlightthickness=0, bd=0)
        self.owner = owner           # объект с атрибутом dialog (приложение или окно)
        self.title = title
        self.text = text
        self.buttons = buttons

        # иконка в цветном кружке - отдельный маленький холст
        self.icon = tk.Canvas(self, width=64, height=64, bg=SURFACE, highlightthickness=0, bd=0)
        self.icon.create_oval(2, 2, 62, 62, fill=tint, outline="")
        icons.DIALOG_ICONS.get(kind, icons.draw_bell)(self.icon, 32, 32, 28, accent)

        font = tkfont.Font(root=self, family=FONTS["ui"], size=12, weight="bold")
        self.button_widgets = []
        for index, (label, callback, style) in enumerate(buttons):
            button = CanvasButton(self, lambda i=index: self.press(i),
                                  max(130, font.measure(label) + 48), 44, text=label,
                                  style=style, accent=accent, bg=SURFACE)
            self.button_widgets.append(button)

        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.bind("<Configure>", self._layout)
        self.bind("<Escape>", lambda e: self.cancel())
        self.bind("<Return>", lambda e: self.confirm())
        self.bind("<KP_Enter>", lambda e: self.confirm())
        self.focus_set()

    def _layout(self, event=None):
        """Рисует карточку по центру; вызывается при каждом изменении размера."""
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        cx = w / 2
        text_w = self.CARD_W - 64
        title = self.create_text(cx, 0, text=self.title, width=text_w, justify="center",
                                 fill=INK, font=ui_font(16, "bold"), anchor="n")
        msg = self.create_text(cx, 0, text=self.text, width=text_w, justify="center",
                               fill=MUTED, font=ui_font(12), anchor="n")
        title_h = self.bbox(title)[3] - self.bbox(title)[1]
        msg_h = self.bbox(msg)[3] - self.bbox(msg)[1]
        card_h = 28 + 64 + 16 + title_h + 8 + msg_h + 26 + 44 + 26
        top = (h - card_h) / 2
        round_rect(self, cx - self.CARD_W / 2, top, cx + self.CARD_W / 2, top + card_h, 20,
                   fill=SURFACE)
        self.tag_raise(title)
        self.tag_raise(msg)
        self.create_window(cx, top + 28, window=self.icon, anchor="n")
        y = top + 28 + 64 + 16
        self.coords(title, cx, y)
        self.coords(msg, cx, y + title_h + 8)
        # кнопки в ряд по центру низа карточки
        total = sum(b.w for b in self.button_widgets) + 12 * (len(self.button_widgets) - 1)
        x = cx - total / 2
        for button in self.button_widgets:
            self.create_window(x, top + card_h - 26, window=button, anchor="sw")
            x += button.w + 12

    def press(self, index):
        """Нажимает кнопку номер index: закрывает диалог и вызывает её функцию."""
        callback = self.buttons[index][1]
        self.close()
        if callback is not None:
            callback()

    def confirm(self):
        self.press(len(self.buttons) - 1)

    def cancel(self):
        self.press(0)

    def close(self):
        if self.owner.dialog is self:
            self.owner.dialog = None
        self.destroy()


# ---------- дополнительные окна ----------

class WindowHeader(tk.Frame):
    """Шапка дополнительного окна: иконка в кружке, заголовок и подзаголовок."""

    def __init__(self, parent, icon, title, subtitle, accent, tint):
        super().__init__(parent, bg=tint)
        self.icon_func = icon
        self.icon = tk.Canvas(self, width=48, height=48, highlightthickness=0, bd=0)
        self.icon.pack(side="left")
        text = tk.Frame(self)
        text.pack(side="left", padx=(14, 0))
        self.title_label = tk.Label(text, text=title, fg=INK, font=ui_font(19, "bold"))
        self.title_label.pack(anchor="w")
        self.subtitle_label = tk.Label(text, text=subtitle, fg=MUTED, font=ui_font(12))
        self.subtitle_label.pack(anchor="w")
        self.text_frame = text
        self.set_colors(accent, tint)

    def set_colors(self, accent, tint):
        for widget in (self, self.icon, self.text_frame, self.title_label, self.subtitle_label):
            widget.config(bg=tint)
        self.icon.delete("all")
        self.icon.create_oval(2, 2, 46, 46, fill=mix(tint, accent, 0.14), outline="")
        self.icon_func(self.icon, 24, 24, 24, accent)


class SettingsWindow(tk.Toplevel):
    """Окно «Настройки»: длительности трёх режимов, меняются счётчиками."""

    WIDTH, HEIGHT = 500, 430
    FIELDS = (("work", "Работа"),
              ("short", "Короткий перерыв"),
              ("long", "Длинный перерыв"))

    def __init__(self, app, minimum, maximum):
        super().__init__(app.root)
        self.app = app
        accent, tint = app.mode_colors()
        self.title("Настройки")
        self.configure(bg=tint)
        self.resizable(False, False)
        self.transient(app.root)
        center_over(self, app.root, self.WIDTH, self.HEIGHT)

        WindowHeader(self, icons.draw_gear, "Настройки", "Длительность режимов в минутах",
                     accent, tint).pack(fill="x", padx=28, pady=(24, 20))

        panel = Panel(self, self.WIDTH - 56, 3 * 68 + 12, tint)
        panel.pack(padx=28)
        self.steppers = {}
        label_font = tkfont.Font(root=self, family=FONTS["ui"], size=13)
        for row, (key, label) in enumerate(self.FIELDS):
            y = 6 + row * 68 + 34
            panel.create_oval(22, y - 5, 32, y + 5, fill=MODE_COLORS[key][0], outline="")
            stepper = Stepper(panel, app.storage.settings[key], minimum, maximum, accent)
            label = fit_text(label_font, label, panel.w - 16 - stepper.w - 44 - 12)
            panel.create_text(44, y, text=label, anchor="w", fill=INK, font=label_font)
            panel.add(stepper, panel.w - 16, y, anchor="e")
            self.steppers[key] = stepper
            if row < 2:
                panel.create_line(22, y + 34, panel.w - 22, y + 34, fill=HOVER, width=1)

        buttons = tk.Frame(self, bg=tint)
        buttons.pack(fill="x", padx=28, pady=(22, 0))
        self.save_button = CanvasButton(buttons, self.save, 150, 46, text="Сохранить",
                                        style="primary", accent=accent, bg=tint)
        self.save_button.pack(side="right")
        self.cancel_button = CanvasButton(buttons, self.destroy, 120, 46, text="Отмена",
                                          style="soft", accent=accent, bg=tint)
        self.cancel_button.pack(side="right", padx=(0, 12))

        self.bind("<Return>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.destroy())
        self.focus_set()

    def save(self):
        """Передаёт значения счётчиков в приложение (они всегда в пределах 1-90)."""
        values = {key: self.steppers[key].value for key, _ in self.FIELDS}
        self.app.apply_settings(values)
        self.destroy()


class StatsWindow(tk.Toplevel):
    """Окно «Статистика»: три показателя и столбчатая диаграмма за 7 дней."""

    WIDTH, HEIGHT = 600, 556
    CHART_W, CHART_H = 544, 296

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Статистика")
        self.resizable(False, False)
        self.transient(app.root)
        center_over(self, app.root, self.WIDTH, self.HEIGHT)
        self.bind("<Escape>", lambda e: self.destroy())

        accent, tint = app.mode_colors()
        self.header = WindowHeader(self, icons.draw_bars, "Статистика",
                                   "Ваш фокус за последнюю неделю", accent, tint)
        self.header.pack(fill="x", padx=28, pady=(24, 18))

        # три показателя в ряд; все виджеты с фоном окна собираем в self.tinted
        self.figures = tk.Frame(self)
        self.figures.pack(fill="x", padx=28, pady=(0, 18))
        self.tinted = [self, self.figures]
        self.today_label = self._figure(0, "помидоры за сегодня")
        self.minutes_label = self._figure(1, "минуты фокуса")
        self.tasks_label = self._figure(2, "выполненные задачи")

        self.chart = Panel(self, self.CHART_W, self.CHART_H, tint)
        self.chart.pack(padx=28)
        self.refresh()

    def _figure(self, column, caption):
        """Крупное число и подпись под ним. Возвращает Label числа."""
        cell = tk.Frame(self.figures)
        cell.grid(row=0, column=column, sticky="w")
        self.figures.grid_columnconfigure(column, weight=1, uniform="fig")
        number = tk.Label(cell, text="0", fg=INK, font=digits_font(38))
        number.pack(anchor="w")
        label = tk.Label(cell, text=caption, fg=MUTED, font=ui_font(12),
                         wraplength=(self.WIDTH - 56) // 3 - 12, justify="left")
        label.pack(anchor="w")
        self.tinted += [cell, number, label]
        return number

    def refresh(self):
        """Обновляет цвета, числа и перерисовывает диаграмму."""
        storage = self.app.storage
        today = date.today()
        accent, tint = self.app.mode_colors()
        for widget in self.tinted:
            widget.config(bg=tint)
        self.header.set_colors(accent, tint)
        self.chart.set_bg(tint)
        self.today_label.config(text=str(storage.pomodoros_on(today)), fg=accent)
        self.minutes_label.config(text=str(storage.minutes_on(today)))
        self.tasks_label.config(text=str(storage.done_tasks_count()))
        self._draw_chart(storage.last_days(7), today, accent)

    def _draw_chart(self, days, today, accent):
        """Столбцы со скруглёнными углами; сегодняшний - цветом режима."""
        c = self.chart
        c.delete("chart")
        total = sum(count for _, count in days)
        average = total / len(days)
        c.create_text(24, 30, text="Помидоры по дням", anchor="w", fill=INK,
                      font=ui_font(14, "bold"), tags="chart")
        c.create_text(self.CHART_W - 24, 30, anchor="e", fill=MUTED, font=ui_font(12),
                      text=f"Всего {total}, в среднем {average:.1f}".replace(".", ","),
                      tags="chart")

        top, bottom = 82, self.CHART_H - 60
        max_value = max([count for _, count in days] + [1])
        slot = (self.CHART_W - 32) / len(days)
        bar_w = 40
        if total > 0:
            # пунктир среднего рисуем первым, чтобы столбцы легли поверх
            y = bottom - (bottom - top) * average / max_value
            c.create_line(20, y, self.CHART_W - 20, y, fill=mix(accent, SURFACE, 0.4),
                          dash=(3, 4), tags="chart")
        for i, (day, count) in enumerate(days):
            cx = 16 + slot * i + slot / 2
            is_today = day == today
            if count > 0:
                height = (bottom - top) * count / max_value
                color = accent if is_today else mix(accent, SURFACE, 0.62)
                round_rect(c, cx - bar_w / 2, bottom - height, cx + bar_w / 2, bottom, 10,
                           fill=color, outline="", tags="chart")
                c.create_text(cx, bottom - height - 14, text=str(count), tags="chart",
                              fill=accent if is_today else INK, font=digits_font(15))
            else:
                round_rect(c, cx - bar_w / 2, bottom - 4, cx + bar_w / 2, bottom, 2,
                           fill=HOVER, outline="", tags="chart")
            c.create_text(cx, bottom + 20, text=WEEKDAYS[day.weekday()], tags="chart",
                          fill=INK if is_today else MUTED,
                          font=ui_font(12, "bold" if is_today else "normal"))
            c.create_text(cx, bottom + 38, text=day.strftime("%d.%m"), tags="chart",
                          fill=mix(MUTED, SURFACE, 0.25), font=ui_font(10))
