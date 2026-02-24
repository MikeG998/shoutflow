"""Settings window UI using PyQt6."""

from typing import Optional, Callable

from shoutflow.ai.prompts import STYLE_MAP, STYLE_DISPLAY_NAMES
from shoutflow.audio.recorder import AudioRecorder
from shoutflow.config.settings import SettingsManager
from shoutflow.config.dictionary import DictionaryManager
from shoutflow.config.snippets import SnippetManager
from shoutflow.utils.logger import log

try:
    from PyQt6.QtWidgets import (
        QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
        QLabel, QLineEdit, QComboBox, QCheckBox, QPushButton,
        QListWidget, QListWidgetItem, QInputDialog, QGroupBox,
        QFormLayout, QMessageBox, QTextEdit,
    )
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QFont

    HAS_QT = True
except ImportError:
    HAS_QT = False


class SettingsWindow:
    """Settings dialog with tabs for general, dictionary, and snippets."""

    def __init__(
        self,
        settings_mgr: SettingsManager,
        dictionary_mgr: DictionaryManager,
        snippet_mgr: SnippetManager,
    ):
        self._settings_mgr = settings_mgr
        self._dictionary_mgr = dictionary_mgr
        self._snippet_mgr = snippet_mgr
        self._dialog: Optional[QDialog] = None

    def show(self):
        """Show the settings dialog."""
        if not HAS_QT:
            log.warning("Cannot show settings - PyQt6 not available")
            return

        if self._dialog and self._dialog.isVisible():
            self._dialog.activateWindow()
            return

        self._dialog = QDialog()
        self._dialog.setWindowTitle("ShoutFlow Settings")
        self._dialog.setMinimumSize(500, 450)
        self._dialog.setWindowFlags(
            self._dialog.windowFlags() | Qt.WindowType.WindowStaysOnTopHint
        )

        layout = QVBoxLayout(self._dialog)

        tabs = QTabWidget()
        tabs.addTab(self._create_general_tab(), "General")
        tabs.addTab(self._create_dictionary_tab(), "Dictionary")
        tabs.addTab(self._create_snippets_tab(), "Snippets")
        layout.addWidget(tabs)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self._save_and_close)
        btn_layout.addWidget(save_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self._dialog.close)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)

        self._dialog.show()

    def _create_general_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        s = self._settings_mgr.settings

        # API group
        api_group = QGroupBox("OpenAI API")
        api_layout = QFormLayout(api_group)

        self._api_key_input = QLineEdit(s.openai_api_key)
        self._api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key_input.setPlaceholderText("sk-...")
        api_layout.addRow("API Key:", self._api_key_input)

        self._gpt_model_input = QComboBox()
        self._gpt_model_input.addItems(["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1-nano"])
        self._gpt_model_input.setCurrentText(s.gpt_model)
        api_layout.addRow("GPT Model:", self._gpt_model_input)

        layout.addWidget(api_group)

        # Audio / Microphone group
        audio_group = QGroupBox("Audio")
        audio_layout = QFormLayout(audio_group)

        self._mic_input = QComboBox()
        self._mic_input.addItem("System Default", "")
        try:
            for dev in AudioRecorder.list_input_devices():
                self._mic_input.addItem(dev["name"], dev["name"])
        except Exception as e:
            log.warning("Could not enumerate audio devices: %s", e)

        # Select the currently configured device
        current_mic_idx = self._mic_input.findData(s.mic_device_name)
        if current_mic_idx >= 0:
            self._mic_input.setCurrentIndex(current_mic_idx)
        audio_layout.addRow("Microphone:", self._mic_input)

        layout.addWidget(audio_group)

        # Hotkey group
        hotkey_group = QGroupBox("Hotkey")
        hotkey_layout = QFormLayout(hotkey_group)

        self._hotkey_input = QLineEdit(s.hotkey_combination)
        hotkey_layout.addRow("Combination:", self._hotkey_input)

        self._mode_input = QComboBox()
        self._mode_input.addItems(["hold", "toggle"])
        self._mode_input.setCurrentText(s.hotkey_mode)
        hotkey_layout.addRow("Mode:", self._mode_input)

        layout.addWidget(hotkey_group)

        # Behavior group
        behavior_group = QGroupBox("Behavior")
        behavior_layout = QVBoxLayout(behavior_group)

        self._post_processing_cb = QCheckBox("AI post-processing (cleanup, formatting)")
        self._post_processing_cb.setChecked(s.post_processing)
        behavior_layout.addWidget(self._post_processing_cb)

        self._developer_mode_cb = QCheckBox("Developer mode (code-aware formatting)")
        self._developer_mode_cb.setChecked(s.developer_mode)
        behavior_layout.addWidget(self._developer_mode_cb)

        self._sounds_cb = QCheckBox("Play sounds on start/stop")
        self._sounds_cb.setChecked(s.play_sounds)
        behavior_layout.addWidget(self._sounds_cb)

        self._overlay_cb = QCheckBox("Show recording overlay")
        self._overlay_cb.setChecked(s.show_overlay)
        behavior_layout.addWidget(self._overlay_cb)

        layout.addWidget(behavior_group)

        # Output Style group
        style_group = QGroupBox("Output Style")
        style_layout = QFormLayout(style_group)

        self._style_input = QComboBox()
        # Populate with style keys and display names
        for key in STYLE_MAP:
            display = STYLE_DISPLAY_NAMES.get(key, key)
            self._style_input.addItem(display, key)
        # Set current value
        current_idx = self._style_input.findData(s.active_style)
        if current_idx >= 0:
            self._style_input.setCurrentIndex(current_idx)
        style_layout.addRow("Active Style:", self._style_input)

        style_hint = QLabel(
            "Styles transform your voice into a specific output format.\n"
            "\"None\" uses standard tone-based cleanup."
        )
        style_hint.setWordWrap(True)
        font = style_hint.font()
        font.setPointSize(font.pointSize() - 1)
        style_hint.setFont(font)
        style_layout.addRow(style_hint)

        layout.addWidget(style_group)
        layout.addStretch()

        return widget

    def _create_dictionary_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        layout.addWidget(QLabel(
            "Custom words and names that ShoutFlow should recognize.\n"
            "These are used to improve transcription accuracy."
        ))

        self._dict_list = QListWidget()
        for word in self._dictionary_mgr.words:
            self._dict_list.addItem(word)
        layout.addWidget(self._dict_list)

        btn_layout = QHBoxLayout()
        add_btn = QPushButton("Add Word")
        add_btn.clicked.connect(self._add_dict_word)
        btn_layout.addWidget(add_btn)

        remove_btn = QPushButton("Remove Selected")
        remove_btn.clicked.connect(self._remove_dict_word)
        btn_layout.addWidget(remove_btn)

        layout.addLayout(btn_layout)
        return widget

    def _create_snippets_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        layout.addWidget(QLabel(
            "Voice shortcuts that expand to full text.\n"
            "Say the trigger phrase and it will be replaced with the expansion."
        ))

        self._snippet_list = QListWidget()
        for trigger, expansion in self._snippet_mgr.snippets.items():
            display = f"{trigger}  ->  {expansion[:60]}{'...' if len(expansion) > 60 else ''}"
            self._snippet_list.addItem(display)
        layout.addWidget(self._snippet_list)

        btn_layout = QHBoxLayout()
        add_btn = QPushButton("Add Snippet")
        add_btn.clicked.connect(self._add_snippet)
        btn_layout.addWidget(add_btn)

        remove_btn = QPushButton("Remove Selected")
        remove_btn.clicked.connect(self._remove_snippet)
        btn_layout.addWidget(remove_btn)

        layout.addLayout(btn_layout)
        return widget

    def _add_dict_word(self):
        word, ok = QInputDialog.getText(self._dialog, "Add Word", "Enter word or name:")
        if ok and word.strip():
            self._dictionary_mgr.add(word.strip())
            self._dict_list.addItem(word.strip())

    def _remove_dict_word(self):
        current = self._dict_list.currentItem()
        if current:
            self._dictionary_mgr.remove(current.text())
            self._dict_list.takeItem(self._dict_list.row(current))

    def _add_snippet(self):
        trigger, ok1 = QInputDialog.getText(
            self._dialog, "Add Snippet", "Trigger phrase (what you say):"
        )
        if not ok1 or not trigger.strip():
            return
        expansion, ok2 = QInputDialog.getMultiLineText(
            self._dialog, "Add Snippet", "Expansion text (what gets typed):"
        )
        if ok2 and expansion.strip():
            self._snippet_mgr.add(trigger.strip(), expansion.strip())
            display = f"{trigger.strip()}  ->  {expansion.strip()[:60]}"
            self._snippet_list.addItem(display)

    def _remove_snippet(self):
        current = self._snippet_list.currentItem()
        if current:
            trigger = current.text().split("  ->  ")[0]
            self._snippet_mgr.remove(trigger)
            self._snippet_list.takeItem(self._snippet_list.row(current))

    def _save_and_close(self):
        self._settings_mgr.update(
            openai_api_key=self._api_key_input.text().strip(),
            gpt_model=self._gpt_model_input.currentText(),
            mic_device_name=self._mic_input.currentData(),
            hotkey_combination=self._hotkey_input.text().strip(),
            hotkey_mode=self._mode_input.currentText(),
            post_processing=self._post_processing_cb.isChecked(),
            developer_mode=self._developer_mode_cb.isChecked(),
            play_sounds=self._sounds_cb.isChecked(),
            show_overlay=self._overlay_cb.isChecked(),
            active_style=self._style_input.currentData(),
        )
        log.info("Settings saved from UI")
        if self._dialog:
            self._dialog.close()
