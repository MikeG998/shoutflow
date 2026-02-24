"""Microphone audio recorder using sounddevice."""

import io
import struct
import threading
import time
from typing import Optional

import numpy as np
import sounddevice as sd

from shoutflow.utils.logger import log


class AudioRecorder:
    """Records audio from a microphone.

    Captures 16-bit PCM audio at the configured sample rate.
    Provides the recording as an in-memory WAV file for the Whisper API.
    """

    def __init__(self, sample_rate: int = 16000, channels: int = 1, device: Optional[int] = None):
        self.sample_rate = sample_rate
        self.channels = channels
        self.device = device  # None = system default
        self._frames: list[np.ndarray] = []
        self._is_recording = False
        self._is_paused = False
        self._stream: Optional[sd.InputStream] = None
        self._lock = threading.Lock()
        self._start_time: float = 0.0

    @staticmethod
    def list_input_devices() -> list[dict]:
        """Return a list of available audio input devices.

        Each entry is a dict with keys: 'index', 'name', 'max_input_channels'.
        Only devices with at least one input channel are included.
        """
        devices = sd.query_devices()
        inputs = []
        for i, dev in enumerate(devices):
            if dev["max_input_channels"] > 0:
                inputs.append({
                    "index": i,
                    "name": dev["name"],
                    "max_input_channels": dev["max_input_channels"],
                })
        return inputs

    @staticmethod
    def resolve_device_by_name(name: str) -> Optional[int]:
        """Resolve a device name to its sounddevice index, or None if not found."""
        if not name:
            return None
        for dev in AudioRecorder.list_input_devices():
            if dev["name"] == name:
                return dev["index"]
        log.warning("Configured mic device '%s' not found, falling back to default", name)
        return None

    @property
    def is_recording(self) -> bool:
        return self._is_recording

    @property
    def is_paused(self) -> bool:
        return self._is_paused

    @property
    def duration(self) -> float:
        """Current recording duration in seconds."""
        if self._is_recording:
            return time.time() - self._start_time
        total_samples = sum(len(f) for f in self._frames)
        return total_samples / self.sample_rate

    def start(self):
        """Start recording from the configured microphone."""
        with self._lock:
            if self._is_recording:
                log.warning("Already recording")
                return

            self._frames = []
            self._is_recording = True
            self._is_paused = False
            self._start_time = time.time()

            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                callback=self._audio_callback,
                blocksize=1024,
                device=self.device,
            )
            self._stream.start()
            log.info(
                "Recording started (rate=%d, ch=%d, device=%s)",
                self.sample_rate, self.channels,
                self.device if self.device is not None else "default",
            )

    def stop(self) -> Optional[bytes]:
        """Stop recording and return WAV file bytes, or None if no audio."""
        with self._lock:
            if not self._is_recording:
                log.warning("Not currently recording")
                return None

            self._is_recording = False
            self._is_paused = False

            if self._stream:
                self._stream.stop()
                self._stream.close()
                self._stream = None

            if not self._frames:
                log.warning("No audio frames captured")
                return None

            audio_data = np.concatenate(self._frames, axis=0)
            duration = len(audio_data) / self.sample_rate
            log.info("Recording stopped (%.1fs, %d samples)", duration, len(audio_data))

            # Skip very short recordings (< 0.3s likely accidental)
            if duration < 0.3:
                log.warning("Recording too short (%.1fs), discarding", duration)
                return None

            wav_bytes = self._to_wav(audio_data)
            self._frames = []
            return wav_bytes

    def pause(self):
        """Pause recording — the mic stream stays open but frames are discarded."""
        with self._lock:
            if self._is_recording and not self._is_paused:
                self._is_paused = True
                log.info("Recording paused")

    def resume(self):
        """Resume a paused recording."""
        with self._lock:
            if self._is_recording and self._is_paused:
                self._is_paused = False
                log.info("Recording resumed")

    def _audio_callback(self, indata: np.ndarray, frames: int, time_info, status):
        """Callback invoked by sounddevice for each audio block."""
        if status:
            log.debug("Audio status: %s", status)
        if self._is_recording and not self._is_paused:
            # indata shape is (frames, channels), flatten to mono
            self._frames.append(indata[:, 0].copy())

    def _to_wav(self, audio: np.ndarray) -> bytes:
        """Convert numpy int16 array to WAV file bytes."""
        buf = io.BytesIO()
        num_samples = len(audio)
        data_size = num_samples * 2  # 16-bit = 2 bytes per sample
        byte_rate = self.sample_rate * self.channels * 2
        block_align = self.channels * 2

        # WAV header
        buf.write(b"RIFF")
        buf.write(struct.pack("<I", 36 + data_size))
        buf.write(b"WAVE")
        # fmt chunk
        buf.write(b"fmt ")
        buf.write(struct.pack("<I", 16))         # chunk size
        buf.write(struct.pack("<H", 1))          # PCM format
        buf.write(struct.pack("<H", self.channels))
        buf.write(struct.pack("<I", self.sample_rate))
        buf.write(struct.pack("<I", byte_rate))
        buf.write(struct.pack("<H", block_align))
        buf.write(struct.pack("<H", 16))         # bits per sample
        # data chunk
        buf.write(b"data")
        buf.write(struct.pack("<I", data_size))
        buf.write(audio.tobytes())

        return buf.getvalue()

    def get_rms(self) -> float:
        """Get RMS level of the most recent audio frame (for visualizing input level)."""
        if self._frames:
            latest = self._frames[-1]
            return float(np.sqrt(np.mean(latest.astype(np.float32) ** 2)) / 32768.0)
        return 0.0
