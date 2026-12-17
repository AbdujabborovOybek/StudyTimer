"""Рисованные иконки StudyTimer.

Каждая иконка - маленькая функция, которая рисует фигуру на холсте Canvas
из простых примитивов: линий со скруглёнными концами, многоугольников и овалов.
Общая сигнатура: draw_xxx(canvas, cx, cy, size, color), где (cx, cy) - центр,
size - сторона квадрата, в который вписана иконка.
"""

import math


def _line_width(size):
    """Толщина штриха иконки пропорциональна её размеру."""
    return max(2, round(size * 0.12))


def arc_points(cx, cy, r, start, end, steps=None):
    """Точки дуги окружности. Углы в градусах, 0 - сверху, по часовой стрелке."""
    if steps is None:
        steps = max(2, int(abs(end - start) / 3))
    points = []
    for i in range(steps + 1):
        angle = math.radians(start + (end - start) * i / steps)
        points.append(cx + r * math.sin(angle))
        points.append(cy - r * math.cos(angle))
    return points


def _stroke(canvas, points, color, width):
    """Ломаная линия со скруглёнными концами и стыками."""
    canvas.create_line(*points, fill=color, width=width,
                       capstyle="round", joinstyle="round")


def _triangle(canvas, points, color, size):
    """Треугольник со скруглёнными углами (толстый контур со скруглёнными стыками)."""
    canvas.create_polygon(*points, fill=color, outline=color,
                          width=max(2, round(size * 0.14)), joinstyle="round")


# ---------- управление таймером ----------

def draw_play(canvas, cx, cy, size, color):
    """Треугольник «Старт», чуть сдвинут вправо для оптического центра."""
    h = size * 0.38
    x = cx + size * 0.06
    _triangle(canvas, (x - h * 0.8, cy - h, x + h, cy, x - h * 0.8, cy + h), color, size)


def draw_pause(canvas, cx, cy, size, color):
    """Две вертикальные полоски «Пауза»."""
    w = max(3, round(size * 0.17))
    dx, dy = size * 0.17, size * 0.3
    for x in (cx - dx, cx + dx):
        _stroke(canvas, (x, cy - dy, x, cy + dy), color, w)


def draw_reset(canvas, cx, cy, size, color):
    """Круговая стрелка «Сброс» (против часовой): дуга и уголок-наконечник слева сверху."""
    s = size / 24                      # рисуем в сетке 24x24 с центром (12, 12)
    w = max(2, round(size * 0.1))
    points = arc_points(cx, cy, 8.5 * s, 270, -40, 30)
    points += [cx - 8.6 * s, cy - 4.2 * s]
    canvas.create_line(*points, fill=color, width=w, capstyle="round",
                       joinstyle="round", smooth=True)
    # уголок: вниз и вправо
    _stroke(canvas, (cx - 9 * s, cy - 9.5 * s, cx - 9 * s, cy - 4 * s,
                     cx - 3.5 * s, cy - 4 * s), color, w)


def draw_skip(canvas, cx, cy, size, color):
    """«Следующий режим»: треугольник и вертикальная черта."""
    h = size * 0.3
    x = cx - size * 0.06
    _triangle(canvas, (x - h * 0.9, cy - h, x + h * 0.7, cy, x - h * 0.9, cy + h), color, size)
    bar_x = x + h * 0.7 + size * 0.1
    _stroke(canvas, (bar_x, cy - h, bar_x, cy + h), color, _line_width(size) + 1)


# ---------- задачи ----------

def draw_plus(canvas, cx, cy, size, color):
    d = size * 0.3
    w = _line_width(size) + 1
    _stroke(canvas, (cx - d, cy, cx + d, cy), color, w)
    _stroke(canvas, (cx, cy - d, cx, cy + d), color, w)


def draw_minus(canvas, cx, cy, size, color):
    d = size * 0.3
    _stroke(canvas, (cx - d, cy, cx + d, cy), color, _line_width(size) + 1)


def draw_check(canvas, cx, cy, size, color):
    """Галочка."""
    s = size * 0.5
    _stroke(canvas, (cx - s * 0.55, cy + s * 0.02, cx - s * 0.15, cy + s * 0.42,
                     cx + s * 0.6, cy - s * 0.4), color, _line_width(size) + 1)


def draw_trash(canvas, cx, cy, size, color):
    """Корзина: крышка, ручка, корпус-трапеция и две прорези."""
    w = _line_width(size)
    s = size / 2
    top = cy - s * 0.45
    _stroke(canvas, (cx - s * 0.75, top, cx + s * 0.75, top), color, w)
    _stroke(canvas, (cx - s * 0.25, top - s * 0.28, cx + s * 0.25, top - s * 0.28), color, w)
    body = (cx - s * 0.55, top + s * 0.25, cx - s * 0.4, cy + s * 0.8,
            cx + s * 0.4, cy + s * 0.8, cx + s * 0.55, top + s * 0.25)
    canvas.create_polygon(*body, fill="", outline=color, width=w, joinstyle="round")
    for dx in (-0.15, 0.15):
        _stroke(canvas, (cx + s * dx, top + s * 0.55, cx + s * dx, cy + s * 0.5), color, max(1, w - 1))


# ---------- нижняя панель и окна ----------

def draw_gear(canvas, cx, cy, size, color):
    """Шестерёнка: восемь зубцов-штрихов, кольцо и отверстие."""
    r_ring = size * 0.26
    w = _line_width(size)
    for i in range(8):
        angle = math.radians(i * 45)
        x1 = cx + r_ring * math.sin(angle)
        y1 = cy - r_ring * math.cos(angle)
        x2 = cx + size * 0.42 * math.sin(angle)
        y2 = cy - size * 0.42 * math.cos(angle)
        _stroke(canvas, (x1, y1, x2, y2), color, w + 1)
    canvas.create_oval(cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring,
                       outline=color, width=w + 1)
    hole = size * 0.08
    canvas.create_oval(cx - hole, cy - hole, cx + hole, cy + hole, fill=color, outline="")


def draw_bars(canvas, cx, cy, size, color):
    """Значок статистики: три столбика разной высоты."""
    w = max(3, round(size * 0.16))
    bottom = cy + size * 0.32
    for dx, h in ((-0.28, 0.32), (0.0, 0.64), (0.28, 0.46)):
        x = cx + size * dx
        _stroke(canvas, (x, bottom, x, bottom - size * h), color, w)


def draw_logo(canvas, cx, cy, size, color, track):
    """Знак приложения: кольцо-таймер, заполненное на три четверти."""
    r = size * 0.38
    w = max(3, round(size * 0.16))
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=track, width=w)
    _stroke(canvas, arc_points(cx, cy, r, 0, 270), color, w)


def _speaker_body(canvas, cx, cy, size, color):
    """Корпус динамика: прямоугольник и раструб."""
    s = size
    x = cx - s * 0.16
    canvas.create_polygon(x - s * 0.3, cy - s * 0.12, x - s * 0.12, cy - s * 0.12,
                          x + s * 0.1, cy - s * 0.32, x + s * 0.1, cy + s * 0.32,
                          x - s * 0.12, cy + s * 0.12, x - s * 0.3, cy + s * 0.12,
                          fill=color, outline=color, width=max(2, round(size * 0.08)),
                          joinstyle="round")
    return x + s * 0.1


def draw_speaker(canvas, cx, cy, size, color):
    """Динамик со звуковыми волнами - звук включён."""
    x = _speaker_body(canvas, cx, cy, size, color)
    w = max(2, round(size * 0.09))
    for radius in (size * 0.2, size * 0.38):
        _stroke(canvas, arc_points(x - size * 0.06, cy, radius, 55, 125, 10), color, w)


def draw_speaker_off(canvas, cx, cy, size, color):
    """Динамик с крестиком - звук выключен."""
    x = _speaker_body(canvas, cx, cy, size, color)
    w = _line_width(size)
    d = size * 0.13
    mx = x + size * 0.22
    _stroke(canvas, (mx - d, cy - d, mx + d, cy + d), color, w)
    _stroke(canvas, (mx - d, cy + d, mx + d, cy - d), color, w)


# ---------- диалоги ----------

def draw_bell(canvas, cx, cy, size, color):
    """Колокольчик - уведомление о конце сессии."""
    s = size / 2
    w = _line_width(size)
    body = arc_points(cx, cy - s * 0.15, s * 0.45, -90, 90, 12)
    points = [cx - s * 0.7, cy + s * 0.45, cx - s * 0.45, cy + s * 0.2] + body + \
             [cx + s * 0.45, cy + s * 0.2, cx + s * 0.7, cy + s * 0.45]
    canvas.create_polygon(*points, fill="", outline=color, width=w, joinstyle="round")
    _stroke(canvas, (cx - s * 0.2, cy + s * 0.72, cx + s * 0.2, cy + s * 0.72), color, w)


def draw_alert(canvas, cx, cy, size, color):
    """Восклицательный знак - предупреждение."""
    s = size / 2
    w = _line_width(size) + 1
    _stroke(canvas, (cx, cy - s * 0.6, cx, cy + s * 0.15), color, w)
    d = w * 0.6
    canvas.create_oval(cx - d, cy + s * 0.55 - d, cx + d, cy + s * 0.55 + d, fill=color, outline="")


def draw_empty_list(canvas, cx, cy, size, color):
    """Пустой список: листок с двумя строками и кружками-флажками."""
    s = size / 2
    w = _line_width(size)
    canvas.create_polygon(cx - s * 0.7, cy - s * 0.85, cx + s * 0.7, cy - s * 0.85,
                          cx + s * 0.7, cy + s * 0.85, cx - s * 0.7, cy + s * 0.85,
                          fill="", outline=color, width=w, joinstyle="round")
    for dy in (-0.35, 0.25):
        y = cy + s * dy
        r = s * 0.12
        canvas.create_oval(cx - s * 0.42 - r, y - r, cx - s * 0.42 + r, y + r,
                           outline=color, width=max(1, w - 1))
        _stroke(canvas, (cx - s * 0.15, y, cx + s * 0.45, y), color, w)


# Иконки по видам диалогов
DIALOG_ICONS = {
    "info": draw_bell,
    "warning": draw_alert,
    "danger": draw_trash,
    "success": draw_check,
}
