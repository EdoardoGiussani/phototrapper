"""The bar under the video: the current position, plus two handles to choose the part to cut.

All values are in milliseconds.
"""

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QWidget

HANDLE_WIDTH = 12


class TrimSlider(QWidget):
    # Emitted only when the user moves something with the mouse
    position_moved = Signal(int)
    start_moved = Signal(int)
    end_moved = Signal(int)

    def __init__(self):
        super().__init__()
        self.duration = 0
        self.position = 0
        self.start = 0
        self.end = 0
        self.dragging = None  # "start", "end" or "position"
        self.setFixedHeight(32)

    def set_duration(self, duration: int) -> None:
        self.duration = duration
        self.update()

    def set_position(self, position: int) -> None:
        self.position = position
        self.update()

    def set_start(self, start: int) -> None:
        self.start = self._inside_video(start)
        self.update()

    def set_end(self, end: int) -> None:
        self.end = self._inside_video(end)
        self.update()

    # ---- milliseconds <-> pixels ------------------------------------------

    def _inside_video(self, value: int) -> int:
        return max(0, min(value, self.duration))

    def _bar_width(self) -> int:
        """The bar leaves room for one handle on each side."""
        return self.width() - 2 * HANDLE_WIDTH

    def _to_x(self, value: int) -> float:
        return HANDLE_WIDTH + self._bar_width() * value / max(self.duration, 1)

    def _to_value(self, x: float) -> int:
        return self._inside_video(round((x - HANDLE_WIDTH) * self.duration / self._bar_width()))

    # The handles are outside the chosen part, so they never cover each other
    def _start_handle(self) -> QRectF:
        return QRectF(self._to_x(self.start) - HANDLE_WIDTH, 0, HANDLE_WIDTH, self.height())

    def _end_handle(self) -> QRectF:
        return QRectF(self._to_x(self.end), 0, HANDLE_WIDTH, self.height())

    # ---- drawing ----------------------------------------------------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        colors = self.palette()
        start_x, end_x = self._to_x(self.start), self._to_x(self.end)
        chosen_color = colors.color(QPalette.Highlight)

        painter.fillRect(QRectF(HANDLE_WIDTH, 12, self._bar_width(), 8), colors.color(QPalette.Mid))
        painter.fillRect(QRectF(start_x, 6, max(0, end_x - start_x), 20), chosen_color.lighter(150))
        painter.fillRect(self._start_handle(), chosen_color)
        painter.fillRect(self._end_handle(), chosen_color)
        painter.fillRect(QRectF(self._to_x(self.position) - 1, 0, 3, self.height()), colors.color(QPalette.WindowText))

    # ---- mouse ------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if self._start_handle().contains(event.position()):
            self.dragging = "start"
        elif self._end_handle().contains(event.position()):
            self.dragging = "end"
        else:
            self.dragging = "position"
            self.position_moved.emit(self._to_value(event.position().x()))

    def mouseMoveEvent(self, event) -> None:
        x = event.position().x()
        if self.dragging == "start":
            self.start_moved.emit(min(self._to_value(x + HANDLE_WIDTH / 2), self.end))
        elif self.dragging == "end":
            self.end_moved.emit(max(self._to_value(x - HANDLE_WIDTH / 2), self.start))
        elif self.dragging == "position":
            self.position_moved.emit(self._to_value(x))

    def mouseReleaseEvent(self, event) -> None:
        self.dragging = None
