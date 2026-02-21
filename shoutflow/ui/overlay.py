"""Recording indicator overlay - a small floating window that shows recording status."""

import threading
from typing import Optional

from shoutflow.utils.logger import log

try:
    from PyQt6.QtWidgets import QWidget, QLabel, QVBoxLayout, QApplication
    from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
    from PyQt6.QtGui import QFont, QColor, QPalette

    HAS_QT = True
except ImportError:
    HAS_QT = False
    log.warning("PyQt6 not available - overlay disabled")


class _OverlaySignals(QObject):
    """Signals for thread-safe overlay control."""
    show_signal = pyqtSignal()
    hide_signal = pyqtSignal()
    update_status_signal = pyqtSignal(str)


class RecordingOverlay:
    """A small always-on-top overlay that indicates recording state.

    Shows a red dot and "Recording..." text in the top-right corner of the screen.
    """

    def __init__(self):
        self._widget: Optional[QWidget] = None
        self._label: Optional[QLabel] = None
        self._signals: Optional[_OverlaySignals] = None
        self._pulse_timer: Optional[QTimer] = None
        self._pulse_state = False

    def init_ui(self, app: QApplication):
        """Initialize the overlay widget. Must be called from the Qt main thread."""
        if not HAS_QT:
            return

        self._signals = _OverlaySignals()
        self._signals.show_signal.connect(self._do_show)
        self._signals.hide_signal.connect(self._do_hide)
        self._signals.update_status_signal.connect(self._do_update_status)

        self._widget = QWidget()
        self._widget.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self._widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._widget.setFixedSize(200, 40)

        # Position in top-right corner
        screen = app.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self._widget.move(geo.width() - 220, 20)

        layout = QVBoxLayout(self._widget)
        layout.setContentsMargins(10, 5, 10, 5)

        self._label = QLabel("Recording...")
        self._label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self._label.setStyleSheet(
            "QLabel {"
            "  color: white;"
            "  background-color: rgba(220, 38, 38, 200);"
            "  border-radius: 8px;"
            "  padding: 6px 14px;"
            "}"
        )
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._label)

        # Pulse timer for visual feedback
        self._pulse_timer = QTimer()
        self._pulse_timer.timeout.connect(self._pulse)
        self._pulse_timer.setInterval(600)

        self._widget.hide()

    def show(self):
        """Show the recording overlay (thread-safe)."""
        if self._signals:
            self._signals.show_signal.emit()

    def hide(self):
        """Hide the recording overlay (thread-safe)."""
        if self._signals:
            self._signals.hide_signal.emit()

    def update_status(self, text: str):
        """Update the overlay status text (thread-safe)."""
        if self._signals:
            self._signals.update_status_signal.emit(text)

    def _do_show(self):
        if self._widget:
            self._pulse_state = False
            if self._label:
                self._label.setText("  Recording...")
                self._label.setStyleSheet(
                    "QLabel {"
                    "  color: white;"
                    "  background-color: rgba(220, 38, 38, 200);"
                    "  border-radius: 8px;"
                    "  padding: 6px 14px;"
                    "}"
                )
            self._widget.show()
            if self._pulse_timer:
                self._pulse_timer.start()

    def _do_hide(self):
        if self._pulse_timer:
            self._pulse_timer.stop()
        if self._widget:
            self._widget.hide()

    def _do_update_status(self, text: str):
        if self._label:
            self._label.setText(text)
            self._label.setStyleSheet(
                "QLabel {"
                "  color: white;"
                "  background-color: rgba(37, 99, 235, 200);"
                "  border-radius: 8px;"
                "  padding: 6px 14px;"
                "}"
            )

    def _pulse(self):
        """Alternate the recording dot for visual pulse effect."""
        if self._label and self._widget and self._widget.isVisible():
            self._pulse_state = not self._pulse_state
            dot = "  " if self._pulse_state else "  "
            self._label.setText(f"{dot}Recording...")
