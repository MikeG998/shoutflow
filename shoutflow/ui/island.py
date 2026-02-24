"""Floating island control bar — compact, always-on-top recording toolbar.

The entire bar background shifts colour per state so the user can tell
what is happening at a glance, even in peripheral vision.
"""

from datetime import datetime
from typing import Optional, Callable

import pyperclip

from shoutflow.ai.prompts import STYLE_MAP, STYLE_DISPLAY_NAMES
from shoutflow.audio.recorder import AudioRecorder
from shoutflow.config.history import HistoryManager
from shoutflow.config.settings import SettingsManager
from shoutflow.utils.logger import log

try:
    from PyQt6.QtWidgets import (
        QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QLabel,
        QApplication, QDialog, QFormLayout, QLineEdit, QComboBox,
        QGraphicsDropShadowEffect, QScrollArea, QFrame, QSizePolicy,
    )
    from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QPoint, QPropertyAnimation, QEasingCurve
    from PyQt6.QtGui import QFont, QColor, QCursor

    HAS_QT = True
except ImportError:
    HAS_QT = False


# ── Bar background per state ────────────────────────────────────────────

_BAR_IDLE = """#bar {
    background: rgba(12, 12, 18, 0.90);
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,0.06);
}"""

_BAR_REC = """#bar {
    background: rgba(45, 8, 8, 0.94);
    border-radius: 12px;
    border: 1px solid rgba(239, 68, 68, 0.40);
}"""

_BAR_PAUSE = """#bar {
    background: rgba(45, 30, 8, 0.94);
    border-radius: 12px;
    border: 1px solid rgba(245, 158, 11, 0.40);
}"""

_BAR_PROC = """#bar {
    background: rgba(8, 12, 45, 0.94);
    border-radius: 12px;
    border: 1px solid rgba(96, 165, 250, 0.40);
}"""

_BAR_STYLES = {
    "idle": _BAR_IDLE,
    "recording": _BAR_REC,
    "paused": _BAR_PAUSE,
    "processing": _BAR_PROC,
}

# ── Button styles ───────────────────────────────────────────────────────

_BTN = """
QPushButton {
    background: transparent;
    border: none; border-radius: 6px;
    color: rgba(255,255,255,0.55);
    padding: 0;
}
QPushButton:hover {
    background: rgba(255,255,255,0.10);
    color: rgba(255,255,255,0.90);
}
QPushButton:pressed { background: rgba(255,255,255,0.16); }
QPushButton:disabled { color: rgba(255,255,255,0.12); }
"""

_BTN_REC = """
QPushButton {
    background: #ef4444;
    border: none; border-radius: 6px;
    color: white; padding: 0;
}
QPushButton:hover  { background: #dc2626; }
QPushButton:pressed { background: #b91c1c; }
"""

# ── Settings popup styles ───────────────────────────────────────────────

_POPUP = """
#popup {
    background: rgba(12, 12, 18, 0.96);
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,0.08);
}
QLabel { color: rgba(255,255,255,0.55); font-size: 11px; }
QLineEdit, QComboBox {
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 6px; color: white;
    padding: 5px 8px; font-size: 11px;
}
QLineEdit:focus, QComboBox:focus {
    border-color: rgba(99,102,241,0.5);
}
QComboBox::drop-down { border: none; padding-right: 6px; }
QComboBox QAbstractItemView {
    background: rgba(12,12,18,0.98); color: white;
    selection-background-color: rgba(99,102,241,0.3);
    border: 1px solid rgba(255,255,255,0.08);
}
QPushButton#save_btn {
    background: rgba(99,102,241,0.8);
    border: none; border-radius: 6px;
    color: white; padding: 6px 16px; font-size: 11px;
}
QPushButton#save_btn:hover { background: rgba(99,102,241,1.0); }
QPushButton#cancel_btn {
    background: rgba(255,255,255,0.06);
    border: none; border-radius: 6px;
    color: rgba(255,255,255,0.5);
    padding: 6px 16px; font-size: 11px;
}
QPushButton#cancel_btn:hover { background: rgba(255,255,255,0.12); }
"""


# ── History dropdown styles ─────────────────────────────────────────────

_HISTORY_PANEL = """
#history_panel {
    background: rgba(12, 12, 18, 0.96);
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,0.08);
}
"""

_HISTORY_EMPTY = """
QLabel#empty_label {
    color: rgba(255,255,255,0.25);
    font-size: 11px;
    padding: 24px 0;
}
"""

_HISTORY_HEADER = """
QLabel#history_title {
    color: rgba(255,255,255,0.50);
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.5px;
    padding: 0;
}
"""

_HISTORY_CLEAR = """
QPushButton#clear_btn {
    background: transparent;
    border: none;
    color: rgba(255,255,255,0.25);
    font-size: 10px;
    padding: 0;
}
QPushButton#clear_btn:hover {
    color: rgba(239, 68, 68, 0.8);
}
"""

_HISTORY_ITEM = """
QFrame#history_item {
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 0;
}
QFrame#history_item:hover {
    background: rgba(255,255,255,0.06);
}
"""

_HISTORY_SCROLL = """
QScrollArea {
    background: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 4px;
    margin: 2px 1px 2px 0;
}
QScrollBar::handle:vertical {
    background: rgba(255,255,255,0.10);
    border-radius: 2px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(255,255,255,0.18);
}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: none;
    height: 0;
}
"""


# ── Thread-safe signal bridge ───────────────────────────────────────────

class _IslandSignals(QObject):
    state_changed = pyqtSignal(str)
    history_changed = pyqtSignal()


# ── Draggable top-level widget ──────────────────────────────────────────

class _IslandWidget(QWidget):
    def __init__(self):
        super().__init__()
        self._drag_pos: Optional[QPoint] = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event):
        if self._drag_pos and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, _event):
        self._drag_pos = None


# ── History Dropdown ─────────────────────────────────────────────────────

class HistoryDropdown:
    """Popup panel showing recent transcriptions above the island.

    Each item displays a timestamp and a text preview.  Clicking an item
    copies the full transcription text to the clipboard.
    """

    PANEL_W = 320
    PANEL_MAX_H = 360

    def __init__(self, history_mgr: HistoryManager):
        self._history = history_mgr
        self._dialog: Optional[QDialog] = None
        self._scroll_content: Optional[QWidget] = None
        self._scroll_layout: Optional[QVBoxLayout] = None
        self._empty_label: Optional[QLabel] = None

    @property
    def is_visible(self) -> bool:
        return self._dialog is not None and self._dialog.isVisible()

    # ── public API ──────────────────────────────────────────────────

    def toggle(self, anchor: Optional[QWidget] = None):
        """Show or hide the dropdown."""
        if self.is_visible:
            self.hide()
        else:
            self.show(anchor)

    def show(self, anchor: Optional[QWidget] = None):
        if not HAS_QT:
            return
        # Rebuild every time so we pick up new entries
        self._build(anchor)
        if self._dialog:
            self._dialog.show()

    def hide(self):
        if self._dialog:
            self._dialog.close()
            self._dialog = None

    def refresh(self):
        """Re-populate without closing (called via signal after new entry)."""
        if self.is_visible and self._scroll_layout is not None:
            self._populate()

    # ── build ───────────────────────────────────────────────────────

    def _build(self, anchor: Optional[QWidget] = None):
        # Tear down previous
        if self._dialog:
            self._dialog.close()

        self._dialog = QDialog()
        self._dialog.setWindowTitle("History")
        self._dialog.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Dialog
        )
        self._dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Container
        panel = QWidget(self._dialog)
        panel.setObjectName("history_panel")
        panel.setStyleSheet(_HISTORY_PANEL)

        dlg_layout = QHBoxLayout(self._dialog)
        dlg_layout.setContentsMargins(0, 0, 0, 0)
        dlg_layout.addWidget(panel)

        vbox = QVBoxLayout(panel)
        vbox.setContentsMargins(14, 12, 14, 10)
        vbox.setSpacing(6)

        # Header row
        header_row = QHBoxLayout()
        title = QLabel("RECENT")
        title.setObjectName("history_title")
        title.setStyleSheet(_HISTORY_HEADER)
        title.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        header_row.addWidget(title)
        header_row.addStretch()

        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("clear_btn")
        clear_btn.setStyleSheet(_HISTORY_CLEAR)
        clear_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        clear_btn.setFont(QFont("Segoe UI", 8))
        clear_btn.setFixedHeight(16)
        clear_btn.clicked.connect(self._on_clear)
        header_row.addWidget(clear_btn)
        vbox.addLayout(header_row)

        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll.setStyleSheet(_HISTORY_SCROLL)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._scroll_content = QWidget()
        self._scroll_layout = QVBoxLayout(self._scroll_content)
        self._scroll_layout.setContentsMargins(0, 0, 0, 0)
        self._scroll_layout.setSpacing(2)
        scroll.setWidget(self._scroll_content)

        vbox.addWidget(scroll)

        # Empty label (shown when no history)
        self._empty_label = QLabel("No transcriptions yet")
        self._empty_label.setObjectName("empty_label")
        self._empty_label.setStyleSheet(_HISTORY_EMPTY)
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setFont(QFont("Segoe UI", 9))
        self._scroll_layout.addWidget(self._empty_label)

        # Populate items
        self._populate()

        # Drop shadow
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 100))
        shadow.setOffset(0, 4)
        panel.setGraphicsEffect(shadow)

        # Size
        entries = self._history.entries
        item_h = 52
        header_h = 42
        padding = 22
        content_h = max(item_h, len(entries) * item_h) + header_h + padding
        panel_h = min(content_h, self.PANEL_MAX_H)
        self._dialog.setFixedSize(self.PANEL_W, panel_h)

        # Position above anchor
        if anchor:
            pos = anchor.mapToGlobal(QPoint(0, 0))
            self._dialog.move(
                pos.x() + (anchor.width() - self.PANEL_W) // 2,
                pos.y() - panel_h - 8,
            )

    def _populate(self):
        """Fill the scroll area with history entries (most recent first)."""
        if self._scroll_layout is None:
            return

        # Clear existing items
        while self._scroll_layout.count():
            child = self._scroll_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        entries = self._history.entries
        if not entries:
            self._empty_label = QLabel("No transcriptions yet")
            self._empty_label.setObjectName("empty_label")
            self._empty_label.setStyleSheet(_HISTORY_EMPTY)
            self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._empty_label.setFont(QFont("Segoe UI", 9))
            self._scroll_layout.addWidget(self._empty_label)
            return

        # Most recent first
        for entry in reversed(entries):
            item = self._make_item(entry.text, entry.timestamp)
            self._scroll_layout.addWidget(item)

        # Push items to the top
        self._scroll_layout.addStretch()

    def _make_item(self, text: str, timestamp_iso: str) -> QFrame:
        """Build a single clickable history row."""
        frame = QFrame()
        frame.setObjectName("history_item")
        frame.setStyleSheet(_HISTORY_ITEM)
        frame.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        frame.setFixedHeight(46)

        row = QVBoxLayout(frame)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(2)

        # Top row: timestamp
        try:
            dt = datetime.fromisoformat(timestamp_iso)
            time_str = dt.strftime("%I:%M %p").lstrip("0")
            date_str = dt.strftime("%b %d")
            ts_display = f"{date_str}  {time_str}"
        except Exception:
            ts_display = timestamp_iso[:16]

        ts_label = QLabel(ts_display)
        ts_label.setFont(QFont("Segoe UI", 8))
        ts_label.setStyleSheet("color: rgba(255,255,255,0.30); background: transparent;")
        row.addWidget(ts_label)

        # Bottom row: text preview
        preview = text[:80].replace("\n", " ")
        if len(text) > 80:
            preview += "..."
        text_label = QLabel(preview)
        text_label.setFont(QFont("Segoe UI", 9))
        text_label.setStyleSheet("color: rgba(255,255,255,0.75); background: transparent;")
        text_label.setWordWrap(False)
        row.addWidget(text_label)

        # Click handler — copy to clipboard
        full_text = text

        def _copy(event):
            try:
                pyperclip.copy(full_text)
                text_label.setStyleSheet(
                    "color: rgba(99,102,241,0.9); background: transparent;"
                )
                QTimer.singleShot(
                    600,
                    lambda: text_label.setStyleSheet(
                        "color: rgba(255,255,255,0.75); background: transparent;"
                    ),
                )
                log.info("History: copied %d chars to clipboard", len(full_text))
            except Exception as e:
                log.error("History: copy failed: %s", e)

        frame.mousePressEvent = _copy
        return frame

    def _on_clear(self):
        self._history.clear()
        self._populate()


# ── Control Island ──────────────────────────────────────────────────────

class ControlIsland:
    """Compact floating toolbar that hovers over any application.

    * 240 x 34 px — barely larger than a tooltip.
    * The whole bar background + border shifts colour per state so
      the user always knows what is happening.
    * Draggable, minimisable to the taskbar, auto-restores on record.
    """

    IDLE = "idle"
    RECORDING = "recording"
    PAUSED = "paused"
    PROCESSING = "processing"

    _STATUS_TEXT = {
        "idle": "Ready",
        "recording": "  Rec",
        "paused": "  Pause",
        "processing": " ...",
    }
    _STATUS_CLR = {
        "idle": "rgba(255,255,255,0.35)",
        "recording": "#ef4444",
        "paused": "#f59e0b",
        "processing": "#60a5fa",
    }

    def __init__(self, history_mgr: Optional[HistoryManager] = None):
        self._widget: Optional[_IslandWidget] = None
        self._bar: Optional[QWidget] = None
        self._signals: Optional[_IslandSignals] = None
        self._state = self.IDLE
        self._app: Optional[QApplication] = None

        # Callbacks — set by the orchestrator
        self.on_record: Optional[Callable] = None
        self.on_pause: Optional[Callable] = None
        self.on_resume: Optional[Callable] = None
        self.on_stop: Optional[Callable] = None
        self.on_open_settings: Optional[Callable] = None

        self._record_btn: Optional[QPushButton] = None
        self._pause_btn: Optional[QPushButton] = None
        self._stop_btn: Optional[QPushButton] = None
        self._history_btn: Optional[QPushButton] = None
        self._settings_btn: Optional[QPushButton] = None
        self._minimize_btn: Optional[QPushButton] = None
        self._status_label: Optional[QLabel] = None

        self._pulse_timer: Optional[QTimer] = None
        self._pulse_on = False

        # History dropdown
        self._history_mgr = history_mgr
        self._history_dropdown: Optional[HistoryDropdown] = None

    @property
    def widget(self) -> Optional[QWidget]:
        return self._widget

    # ── public API ──────────────────────────────────────────────────

    def init_ui(self, app: QApplication):
        """Build and show the island. Must run on the Qt main thread."""
        if not HAS_QT:
            return

        self._app = app

        self._signals = _IslandSignals()
        self._signals.state_changed.connect(self._apply_state)
        self._signals.history_changed.connect(self._on_history_changed)

        # History dropdown
        if self._history_mgr:
            self._history_dropdown = HistoryDropdown(self._history_mgr)

        # Top-level frameless window — shows in taskbar so user can minimise
        self._widget = _IslandWidget()
        self._widget.setWindowTitle("ShoutFlow")
        self._widget.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self._widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        # Inner bar container (background colour changes per state)
        self._bar = QWidget(self._widget)
        self._bar.setObjectName("bar")
        self._bar.setStyleSheet(_BAR_IDLE)

        outer = QHBoxLayout(self._widget)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._bar)

        row = QHBoxLayout(self._bar)
        row.setContentsMargins(8, 4, 6, 4)
        row.setSpacing(2)

        # Status text
        self._status_label = QLabel("Ready")
        self._status_label.setFont(QFont("Segoe UI", 8))
        self._status_label.setMinimumWidth(52)
        row.addWidget(self._status_label)

        # Action buttons
        self._record_btn = self._make_btn(
            "\u25CF", "Record", self._click_record)          # ●
        self._pause_btn = self._make_btn(
            "\u23F8", "Pause", self._click_pause)             # ⏸
        self._stop_btn = self._make_btn(
            "\u25A0", "Stop", self._click_stop)               # ■

        # Thin divider
        sep = QWidget()
        sep.setFixedSize(1, 16)
        sep.setStyleSheet("background: rgba(255,255,255,0.06);")

        # Utility buttons
        self._history_btn = self._make_btn(
            "\u25F4", "History", self._click_history)          # ◴
        self._settings_btn = self._make_btn(
            "\u2699", "Settings", self._click_settings)       # ⚙
        self._minimize_btn = self._make_btn(
            "\u2500", "Minimize", self._click_minimize)       # ─

        for w in (
            self._record_btn, self._pause_btn, self._stop_btn,
            sep,
            self._history_btn, self._settings_btn, self._minimize_btn,
        ):
            row.addWidget(w)

        # Subtle drop shadow
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(16)
        shadow.setColor(QColor(0, 0, 0, 60))
        shadow.setOffset(0, 2)
        self._bar.setGraphicsEffect(shadow)

        # Recording pulse timer
        self._pulse_timer = QTimer()
        self._pulse_timer.setInterval(500)
        self._pulse_timer.timeout.connect(self._pulse)

        # Size and position
        self._widget.setFixedSize(268, 34)
        self._position_bottom_center()
        self._apply_state(self.IDLE)
        self._widget.show()

    def set_state(self, state: str):
        """Thread-safe state change (called from hotkey / background threads)."""
        if self._signals:
            self._signals.state_changed.emit(state)

    # ── internals ───────────────────────────────────────────────────

    def _make_btn(self, text: str, tooltip: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setToolTip(tooltip)
        btn.setFixedSize(26, 24)
        btn.setFont(QFont("Segoe UI Symbol", 10))
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.setStyleSheet(_BTN)
        btn.clicked.connect(slot)
        return btn

    def _position_bottom_center(self):
        screen = self._app.primaryScreen() if self._app else None
        if screen:
            g = screen.availableGeometry()
            self._widget.move(
                (g.width() - self._widget.width()) // 2,
                g.height() - self._widget.height() - 24,
            )

    # ── state machine ───────────────────────────────────────────────

    def _apply_state(self, state: str):
        self._state = state

        # Auto-restore from taskbar when recording starts
        if state == self.RECORDING and self._widget and self._widget.isMinimized():
            self._widget.showNormal()

        idle = state == self.IDLE
        rec = state == self.RECORDING
        pau = state == self.PAUSED

        # Bar background colour
        self._bar.setStyleSheet(_BAR_STYLES.get(state, _BAR_IDLE))

        # Button enable / disable
        self._record_btn.setEnabled(idle)
        self._pause_btn.setEnabled(rec or pau)
        self._stop_btn.setEnabled(rec or pau)
        self._history_btn.setEnabled(idle)
        self._settings_btn.setEnabled(idle)

        # Record button highlight
        self._record_btn.setStyleSheet(_BTN_REC if idle else _BTN)

        # Pause ↔ Resume
        self._pause_btn.setText("\u25B6" if pau else "\u23F8")   # ▶ / ⏸
        self._pause_btn.setToolTip("Resume" if pau else "Pause")

        # Status text
        clr = self._STATUS_CLR.get(state, self._STATUS_CLR["idle"])
        bold = "font-weight:600;" if not idle else ""
        self._status_label.setText(self._STATUS_TEXT.get(state, state))
        self._status_label.setStyleSheet(
            f"color:{clr};padding-left:2px;{bold}"
        )

        # Pulse animation
        if rec:
            self._pulse_timer.start()
        else:
            self._pulse_timer.stop()

    def _pulse(self):
        """Alternate the red dot next to 'Rec' so it visibly blinks."""
        if self._state == self.RECORDING and self._status_label:
            self._pulse_on = not self._pulse_on
            dot = "\u25CF " if self._pulse_on else "  "      # ● or blank
            self._status_label.setText(f"{dot}Rec")

    # ── click handlers ──────────────────────────────────────────────

    def _click_record(self):
        if self._state == self.IDLE and self.on_record:
            self.on_record()

    def _click_pause(self):
        if self._state == self.RECORDING and self.on_pause:
            self.on_pause()
        elif self._state == self.PAUSED and self.on_resume:
            self.on_resume()

    def _click_stop(self):
        if self._state in (self.RECORDING, self.PAUSED) and self.on_stop:
            self.on_stop()

    def _click_history(self):
        if self._history_dropdown and self._widget:
            self._history_dropdown.toggle(self._widget)

    def _click_settings(self):
        if self.on_open_settings:
            self.on_open_settings()

    def _click_minimize(self):
        if self._widget:
            self._widget.showMinimized()

    def _on_history_changed(self):
        """Refresh the dropdown if it is currently open."""
        if self._history_dropdown:
            self._history_dropdown.refresh()

    def notify_new_entry(self):
        """Thread-safe: signal the island that a new history entry was added."""
        if self._signals:
            self._signals.history_changed.emit()


# ── Quick-settings popup ───────────────────────────────────────────────

class IslandSettingsPopup:
    """Compact popup with the three most-used settings:
    API key, hotkey combination, and hold / toggle mode."""

    def __init__(
        self,
        settings_mgr: SettingsManager,
        on_save: Optional[Callable] = None,
    ):
        self._mgr = settings_mgr
        self._on_save = on_save
        self._dialog: Optional[QDialog] = None

    def show(self, anchor: Optional[QWidget] = None):
        """Open the popup, positioned above *anchor* when provided."""
        if not HAS_QT:
            return
        if self._dialog and self._dialog.isVisible():
            self._dialog.activateWindow()
            return

        s = self._mgr.settings

        self._dialog = QDialog()
        self._dialog.setWindowTitle("ShoutFlow Settings")
        self._dialog.setFixedSize(300, 280)
        self._dialog.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Dialog
        )
        self._dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        container = QWidget(self._dialog)
        container.setObjectName("popup")
        container.setStyleSheet(_POPUP)

        dlg_layout = QHBoxLayout(self._dialog)
        dlg_layout.setContentsMargins(0, 0, 0, 0)
        dlg_layout.addWidget(container)

        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(16, 14, 16, 14)
        vbox.setSpacing(10)

        title = QLabel("Settings")
        title.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        title.setStyleSheet("color: white; font-size: 12px;")
        vbox.addWidget(title)

        form = QFormLayout()
        form.setSpacing(6)

        self._api_input = QLineEdit(s.openai_api_key)
        self._api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_input.setPlaceholderText("sk-...")
        form.addRow("API Key:", self._api_input)

        self._hotkey_input = QLineEdit(s.hotkey_combination)
        self._hotkey_input.setPlaceholderText("ctrl+shift+space")
        form.addRow("Hotkey:", self._hotkey_input)

        self._mode_input = QComboBox()
        self._mode_input.addItems(["hold", "toggle"])
        self._mode_input.setCurrentText(s.hotkey_mode)
        form.addRow("Mode:", self._mode_input)

        self._mic_input = QComboBox()
        self._mic_input.addItem("System Default", "")
        try:
            for dev in AudioRecorder.list_input_devices():
                self._mic_input.addItem(dev["name"], dev["name"])
        except Exception as e:
            log.warning("Could not enumerate audio devices: %s", e)
        current_mic_idx = self._mic_input.findData(s.mic_device_name)
        if current_mic_idx >= 0:
            self._mic_input.setCurrentIndex(current_mic_idx)
        form.addRow("Mic:", self._mic_input)

        self._style_input = QComboBox()
        for key in STYLE_MAP:
            display = STYLE_DISPLAY_NAMES.get(key, key)
            self._style_input.addItem(display, key)
        current_idx = self._style_input.findData(s.active_style)
        if current_idx >= 0:
            self._style_input.setCurrentIndex(current_idx)
        form.addRow("Style:", self._style_input)

        vbox.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("cancel_btn")
        cancel_btn.clicked.connect(self._dialog.close)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("Save")
        save_btn.setObjectName("save_btn")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        vbox.addLayout(btn_row)

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 100))
        shadow.setOffset(0, 4)
        container.setGraphicsEffect(shadow)

        # Position centred above the anchor widget
        if anchor:
            pos = anchor.mapToGlobal(QPoint(0, 0))
            self._dialog.move(
                pos.x() + (anchor.width() - 300) // 2,
                pos.y() - 290,
            )

        self._dialog.show()

    def _save(self):
        self._mgr.update(
            openai_api_key=self._api_input.text().strip(),
            hotkey_combination=self._hotkey_input.text().strip(),
            hotkey_mode=self._mode_input.currentText(),
            mic_device_name=self._mic_input.currentData(),
            active_style=self._style_input.currentData(),
        )
        log.info("Quick settings saved")
        if self._on_save:
            self._on_save()
        if self._dialog:
            self._dialog.close()
