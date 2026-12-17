"""Звуки StudyTimer: синтез коротких WAV-файлов и проигрывание без блокировки.

Звуки не хранятся в папке программы. При первом запуске они «синтезируются»
из синусоид (модули wave, struct, math) и сохраняются во временную папку
системы. Проигрывание запускается в фоне; если что-то не получилось
(нет звуковой карты, нет плеера), программа молча продолжает работу.
"""

import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import wave

RATE = 22050                 # частота дискретизации, Гц
SOUND_DIR = os.path.join(tempfile.gettempdir(), "StudyTimer_sounds")

# Описание звуков. Каждая нота: (начало, длительность, частота в начале,
# частота в конце, громкость, скорость затухания, доля шума).
SOUNDS = {
    # заставка: две мягкие ноты (ми и си)
    "splash": [(0.00, 0.45, 659, 659, 0.30, 6, 0), (0.12, 0.45, 988, 988, 0.25, 6, 0)],
    # старт/пауза: короткий щелчок
    "click": [(0.00, 0.05, 1800, 1200, 0.25, 60, 0.3)],
    # конец сессии: колокольчик из трёх нот (соль, си, ре)
    "bell": [(0.00, 0.9, 784, 784, 0.30, 4, 0), (0.22, 0.9, 988, 988, 0.28, 4, 0),
             (0.44, 1.0, 1175, 1175, 0.26, 3.5, 0)],
    # задача добавлена: мягкий «поп» вверх
    "pop": [(0.00, 0.10, 380, 900, 0.32, 30, 0)],
    # задача выполнена: две быстрые яркие ноты
    "tick": [(0.00, 0.18, 1320, 1320, 0.22, 20, 0), (0.07, 0.25, 1760, 1760, 0.22, 16, 0)],
    # удаление: короткий спуск вниз
    "delete": [(0.00, 0.20, 600, 240, 0.28, 14, 0.05)],
    # предупреждение: две низкие ноты
    "warning": [(0.00, 0.20, 440, 440, 0.28, 10, 0), (0.15, 0.22, 370, 370, 0.28, 10, 0)],
}


def synthesize(notes):
    """Превращает список нот в список отсчётов (числа от -1 до 1)."""
    length = max(start + duration for start, duration, *_ in notes)
    samples = [0.0] * int(length * RATE + RATE * 0.02)
    for start, duration, f0, f1, volume, decay, noise in notes:
        first = int(start * RATE)
        count = int(duration * RATE)
        phase = 0.0
        for i in range(count):
            t = i / RATE
            freq = f0 + (f1 - f0) * i / count            # плавное изменение частоты
            phase += 2 * math.pi * freq / RATE
            attack = min(1.0, t / 0.005)                   # мягкое начало 5 мс
            envelope = attack * math.exp(-decay * t)       # затухание
            tail = min(1.0, (count - i) / (RATE * 0.01))   # без щелчка в конце
            value = math.sin(phase) + 0.25 * math.sin(2 * phase)
            if noise:
                value = value * (1 - noise) + random.uniform(-1, 1) * noise
            samples[first + i] += volume * envelope * tail * value
    return samples


def write_wav(path, samples):
    """Сохраняет отсчёты в 16-битный моно WAV-файл."""
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        frames = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767))
                          for s in samples)
        f.writeframes(frames)


class SoundPlayer:
    """Проигрывает звуки по имени: player.play("bell").

    enabled=False - звук полностью выключен (для тестов и скриптов снимков):
    файлы не создаются, play() ничего не делает.
    muted - выключение звука пользователем (кнопка с динамиком).
    """

    def __init__(self, enabled=True, muted=False):
        self.enabled = enabled
        self.muted = muted
        self.paths = {}
        if enabled:
            self._prepare_files()

    def _prepare_files(self):
        """Синтезирует WAV-файлы один раз; уже готовые файлы не пересоздаются."""
        try:
            os.makedirs(SOUND_DIR, exist_ok=True)
            for name, notes in SOUNDS.items():
                path = os.path.join(SOUND_DIR, name + ".wav")
                if not os.path.exists(path):
                    write_wav(path, synthesize(notes))
                self.paths[name] = path
        except OSError:
            self.enabled = False      # нет доступа к временной папке - живём без звука

    def play(self, name):
        """Запускает звук в фоне и сразу возвращает управление."""
        if not self.enabled or self.muted or name not in self.paths:
            return
        path = self.paths[name]
        try:
            if sys.platform.startswith("win"):
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            elif sys.platform == "darwin":
                self._spawn(["afplay", path])
            else:
                for player in ("paplay", "aplay"):
                    if self._spawn([player, path]):
                        break
        except Exception:
            pass                     # звук - не главное, ошибки не показываем

    @staticmethod
    def _spawn(command):
        """Запускает внешний плеер без ожидания. Возвращает True, если запуск удался."""
        try:
            subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            return False
