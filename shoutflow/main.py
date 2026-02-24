"""ShoutFlow main entry point - wires all components together."""

import os
import sys
import threading
import time
import winsound

from dotenv import load_dotenv

from shoutflow.audio.recorder import AudioRecorder
from shoutflow.ai.transcriber import Transcriber
from shoutflow.ai.processor import PostProcessor
from shoutflow.config.settings import SettingsManager
from shoutflow.config.dictionary import DictionaryManager
from shoutflow.config.history import HistoryManager
from shoutflow.config.snippets import SnippetManager
from shoutflow.input.hotkey import HotkeyListener
from shoutflow.input.injector import TextInjector
from shoutflow.input.window_detect import get_active_window, detect_tone
from shoutflow.ui.tray import SystemTray
from shoutflow.utils.logger import log


class ShoutFlow:
    """Main application controller.

    Orchestrates the flow:
    1. User presses hotkey -> start recording
    2. User releases hotkey -> stop recording
    3. Send audio to Whisper API -> get raw text
    4. Send raw text to GPT -> get cleaned text
    5. Inject cleaned text into the active application
    """

    def __init__(self):
        load_dotenv()

        # Initialize managers
        self._settings_mgr = SettingsManager()
        self._dictionary_mgr = DictionaryManager(self._settings_mgr.data_dir)
        self._snippet_mgr = SnippetManager(self._settings_mgr.data_dir)
        self._history_mgr = HistoryManager(self._settings_mgr.data_dir)

        self._settings = self._settings_mgr.settings

        # Validate API key
        api_key = self._settings_mgr.get_api_key()
        if not api_key:
            log.error(
                "No OpenAI API key found. Set OPENAI_API_KEY environment variable "
                "or configure it in Settings."
            )

        # Initialize components
        mic_device = AudioRecorder.resolve_device_by_name(self._settings.mic_device_name)
        self._recorder = AudioRecorder(
            sample_rate=self._settings.sample_rate,
            channels=self._settings.channels,
            device=mic_device,
        )

        self._transcriber = None
        self._processor = None
        if api_key:
            self._transcriber = Transcriber(api_key, self._settings.whisper_model)
            self._processor = PostProcessor(api_key, self._settings.gpt_model)

        self._injector = TextInjector()

        self._hotkey = HotkeyListener(
            hotkey_combo=self._settings.hotkey_combination,
            mode=self._settings.hotkey_mode,
            on_start=self._on_recording_start,
            on_stop=self._on_recording_stop,
        )

        # UI components
        self._tray = SystemTray(
            on_settings=self._open_settings,
            on_quit=self._quit,
            on_toggle_enabled=self._toggle_enabled,
            settings_mgr=self._settings_mgr,
        )
        self._overlay = None
        self._settings_window = None
        self._island = None
        self._island_settings = None

        self._enabled = True
        self._is_processing = False
        self._qt_app = None

        # Track which window was focused when recording started
        self._recording_window = None

    def run(self):
        """Start ShoutFlow."""
        log.info("=" * 50)
        log.info("ShoutFlow v0.1.0 starting")
        log.info("=" * 50)
        log.info("Hotkey: %s (%s mode)", self._settings.hotkey_combination, self._settings.hotkey_mode)
        log.info("Post-processing: %s", "enabled" if self._settings.post_processing else "disabled")
        log.info("Developer mode: %s", "enabled" if self._settings.developer_mode else "disabled")
        log.info("Output style: %s", self._settings.active_style or "none")

        api_key = self._settings_mgr.get_api_key()
        if api_key:
            log.info("OpenAI API key: configured (%s...)", api_key[:8])
        else:
            log.warning("OpenAI API key: NOT SET - open Settings to configure")

        # Initialize Qt app for overlay
        try:
            from PyQt6.QtWidgets import QApplication
            self._qt_app = QApplication.instance() or QApplication(sys.argv)

            from shoutflow.ui.overlay import RecordingOverlay
            self._overlay = RecordingOverlay()
            self._overlay.init_ui(self._qt_app)

            from shoutflow.ui.island import ControlIsland, IslandSettingsPopup
            self._island = ControlIsland(history_mgr=self._history_mgr)
            self._island.on_record = self._on_recording_start
            self._island.on_pause = self._on_recording_pause
            self._island.on_resume = self._on_recording_resume
            self._island.on_stop = self._on_recording_stop
            self._island.on_open_settings = self._open_island_settings
            self._island.init_ui(self._qt_app)

            self._island_settings = IslandSettingsPopup(
                self._settings_mgr,
                on_save=self._on_island_settings_saved,
            )
        except ImportError:
            log.warning("PyQt6 not available - overlay and island disabled")

        # Start hotkey listener
        self._hotkey.start()

        log.info("ShoutFlow is ready. Press %s to dictate.", self._settings.hotkey_combination)
        log.info("Right-click the tray icon for options.")

        # Run system tray on a separate thread so Qt event loop can run on main
        tray_thread = threading.Thread(target=self._tray.start, daemon=True)
        tray_thread.start()

        # Run Qt event loop on main thread (required for overlay)
        if self._qt_app:
            self._qt_app.exec()
        else:
            # No Qt, just block on tray thread
            try:
                tray_thread.join()
            except KeyboardInterrupt:
                self._quit()

    def _on_recording_start(self):
        """Called when the user presses the hotkey or clicks Record."""
        if not self._enabled or self._is_processing or self._recorder.is_recording:
            return

        # Remember which window is focused
        self._recording_window = get_active_window()

        self._recorder.start()
        self._tray.set_recording(True)

        if self._island:
            self._island.set_state("recording")

        if self._overlay and self._settings.show_overlay:
            self._overlay.show()

        if self._settings.play_sounds:
            self._play_sound("start")

        if self._recording_window:
            log.info("Recording in: %s (%s)", self._recording_window.title[:50], self._recording_window.process_name)

    def _on_recording_pause(self):
        """Pause the current recording (island button only)."""
        if self._recorder.is_recording and not self._recorder.is_paused:
            self._recorder.pause()
            if self._island:
                self._island.set_state("paused")
            if self._overlay and self._settings.show_overlay:
                self._overlay.update_status("  Paused")
            log.info("Recording paused via island")

    def _on_recording_resume(self):
        """Resume a paused recording (island button only)."""
        if self._recorder.is_recording and self._recorder.is_paused:
            self._recorder.resume()
            if self._island:
                self._island.set_state("recording")
            if self._overlay and self._settings.show_overlay:
                self._overlay.show()
            log.info("Recording resumed via island")

    def _on_recording_stop(self):
        """Called when the user releases the hotkey or clicks Stop."""
        if not self._recorder.is_recording:
            return

        self._is_processing = True
        self._tray.set_processing()

        if self._island:
            self._island.set_state("processing")

        if self._overlay and self._settings.show_overlay:
            self._overlay.update_status("  Processing...")

        if self._settings.play_sounds:
            self._play_sound("stop")

        # Stop recording and get audio
        audio_bytes = self._recorder.stop()
        if not audio_bytes:
            log.warning("No audio captured")
            self._finish_processing()
            return

        # Process in background thread to not block hotkey listener
        threading.Thread(
            target=self._process_audio,
            args=(audio_bytes,),
            daemon=True,
        ).start()

    def _process_audio(self, audio_bytes: bytes):
        """Process recorded audio: transcribe -> post-process -> inject."""
        try:
            if not self._transcriber:
                log.error("No transcriber available - check API key")
                self._finish_processing()
                return

            # Step 1: Transcribe with Whisper
            whisper_prompt = self._dictionary_mgr.get_whisper_prompt()
            raw_text = self._transcriber.transcribe(
                audio_bytes,
                prompt=whisper_prompt,
            )

            if not raw_text:
                log.info("No speech detected")
                self._finish_processing()
                return

            # Step 2: Post-process with GPT (if enabled)
            final_text = raw_text
            tone = "general"
            if self._settings.post_processing and self._processor:
                # Determine tone from active window
                if self._recording_window:
                    tone = detect_tone(
                        self._recording_window.process_name,
                        self._settings.app_tones,
                    )
                    # Override to developer if dev mode enabled and tone matches
                    if self._settings.developer_mode and tone == "developer":
                        pass  # already developer
                    elif self._settings.developer_mode and tone == "general":
                        # Keep general unless in a known dev app
                        pass

                active_style = self._settings.active_style or "none"
                final_text = self._processor.process(
                    raw_text,
                    tone=tone,
                    custom_words=self._dictionary_mgr.words or None,
                    snippet_map=self._snippet_mgr.get_map(),
                    style=active_style,
                )
                if active_style != "none":
                    log.info("Applied output style: %s", active_style)

            if not final_text:
                log.warning("Post-processing returned empty text")
                self._finish_processing()
                return

            log.info("Final text (%d chars): '%s'", len(final_text), final_text[:100])

            # Step 3: Record in history
            self._history_mgr.add(final_text, tone=tone)
            if self._island:
                self._island.notify_new_entry()

            # Step 4: Inject into active application
            # Small delay to ensure the target window regains focus
            time.sleep(0.15)
            self._injector.inject(final_text)

        except Exception as e:
            log.error("Processing error: %s", e, exc_info=True)
        finally:
            self._finish_processing()

    def _finish_processing(self):
        """Reset state after processing completes."""
        self._is_processing = False
        self._tray.set_recording(False)
        if self._island:
            self._island.set_state("idle")
        if self._overlay:
            self._overlay.hide()

    def _open_settings(self):
        """Open the full settings window (from tray menu)."""
        try:
            from shoutflow.ui.settings import SettingsWindow

            if not self._settings_window:
                self._settings_window = SettingsWindow(
                    self._settings_mgr,
                    self._dictionary_mgr,
                    self._snippet_mgr,
                )
            self._settings_window.show()
        except Exception as e:
            log.error("Failed to open settings: %s", e)

    def _open_island_settings(self):
        """Open the quick-settings popup anchored to the island."""
        if self._island_settings and self._island:
            self._island_settings.show(self._island.widget)

    def _on_island_settings_saved(self):
        """Re-apply settings after the island popup saves."""
        s = self._settings_mgr.settings

        # Restart hotkey listener with new combo / mode
        self._hotkey.stop()
        self._hotkey = HotkeyListener(
            hotkey_combo=s.hotkey_combination,
            mode=s.hotkey_mode,
            on_start=self._on_recording_start,
            on_stop=self._on_recording_stop,
        )
        self._hotkey.start()

        # Reinitialise AI clients if the API key changed
        api_key = self._settings_mgr.get_api_key()
        if api_key:
            self._transcriber = Transcriber(api_key, s.whisper_model)
            self._processor = PostProcessor(api_key, s.gpt_model)

        # Re-create recorder with the (possibly changed) mic device
        mic_device = AudioRecorder.resolve_device_by_name(s.mic_device_name)
        self._recorder = AudioRecorder(
            sample_rate=s.sample_rate,
            channels=s.channels,
            device=mic_device,
        )

        log.info(
            "Island settings applied (hotkey=%s, mode=%s, mic=%s)",
            s.hotkey_combination,
            s.hotkey_mode,
            s.mic_device_name or "default",
        )

    def _toggle_enabled(self, enabled: bool):
        """Toggle ShoutFlow on/off."""
        self._enabled = enabled
        log.info("ShoutFlow %s", "enabled" if enabled else "disabled")

    def _play_sound(self, sound_type: str):
        """Play a short sound effect."""
        try:
            if sound_type == "start":
                # High-pitched short beep
                winsound.Beep(800, 100)
            elif sound_type == "stop":
                # Lower-pitched short beep
                winsound.Beep(600, 100)
        except Exception:
            pass  # Sound is non-critical

    def _quit(self):
        """Shut down ShoutFlow."""
        log.info("Shutting down ShoutFlow...")
        self._hotkey.stop()
        if self._recorder.is_recording:
            self._recorder.stop()
        self._tray.stop()
        if self._qt_app:
            self._qt_app.quit()


def main():
    """Entry point."""
    app = ShoutFlow()
    app.run()


if __name__ == "__main__":
    main()
