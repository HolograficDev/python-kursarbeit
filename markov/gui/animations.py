from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import QEasingCurve, QObject, QPropertyAnimation, QVariantAnimation
from PyQt6.QtWidgets import QProgressBar, QWidget


def fade_in(window: QWidget, duration: int = 600) -> QPropertyAnimation:
    window.setWindowOpacity(0.0)
    animation = QPropertyAnimation(window, b"windowOpacity", window)
    animation.setDuration(duration)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
    animation.start()
    return animation


def animate_progress(bar: QProgressBar, target: int, duration: int = 280) -> QPropertyAnimation:
    animation = QPropertyAnimation(bar, b"value", bar)
    animation.setDuration(duration)
    animation.setStartValue(bar.value())
    animation.setEndValue(target)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    animation.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
    return animation


class HighlightFader(QObject):
    def __init__(self, parent: QObject, on_value: Callable[[float], None], duration: int = 900) -> None:
        super().__init__(parent)
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(duration)
        self._animation.setStartValue(1.0)
        self._animation.setEndValue(0.18)
        self._animation.setEasingCurve(QEasingCurve.Type.OutQuad)
        self._animation.valueChanged.connect(lambda value: on_value(float(value)))

    def restart(self) -> None:
        self._animation.stop()
        self._animation.start()

    def stop(self) -> None:
        self._animation.stop()
