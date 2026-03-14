"""
stt_handler.py
Speech-to-text using faster-whisper (base model for accuracy on CPU).
Audio recording uses sounddevice (cross-platform, works on Windows).
Push-to-talk: records while the user holds the mic button, stops on release.
"""

import os
import struct
import tempfile
import threading
import wave

import numpy as np

SAMPLE_RATE = 16000
CHANNELS = 1
WHISPER_MODEL_SIZE = "base"  # base (~145MB) gives much better accuracy than tiny

_whisper_model = None
_model_lock = threading.Lock()


def _get_model():
    """Lazy-load the Whisper model."""
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        _whisper_model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
    return _whisper_model


class AudioRecorder:
    """Records audio from the microphone using sounddevice."""

    def __init__(self):
        self._stream = None
        self._tmp_path = None
        self._recording = False
        self._frames = []
        self._lock = threading.Lock()

    def start(self):
        """Begin recording from the microphone."""
        import sounddevice as sd

        self._recording = True
        self._frames = []

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        self._tmp_path = tmp.name
        tmp.close()

        def callback(indata, frames, time_info, status):
            if self._recording:
                with self._lock:
                    self._frames.append(indata.copy())

        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            callback=callback,
        )
        self._stream.start()

    def stop(self) -> str:
        """Stop recording and return the transcribed text."""
        if not self._stream:
            return ""
        self._recording = False

        self._stream.stop()
        self._stream.close()
        self._stream = None

        # Write recorded frames to WAV file
        with self._lock:
            if not self._frames:
                return ""
            audio_data = np.concatenate(self._frames, axis=0)

        with wave.open(self._tmp_path, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)  # 16-bit = 2 bytes
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(audio_data.tobytes())

        return self._transcribe()

    def _transcribe(self) -> str:
        if not self._tmp_path or not os.path.exists(self._tmp_path):
            return ""

        try:
            model = _get_model()
            segments, _ = model.transcribe(self._tmp_path, language="en", beam_size=5)
            text = " ".join(seg.text for seg in segments).strip()
            return text
        except Exception as e:
            print(f"[STT Transcribe Error] {e}")
            return ""
        finally:
            try:
                os.unlink(self._tmp_path)
            except Exception:
                pass


def is_stt_available() -> bool:
    """Check if sounddevice and faster-whisper are available."""
    try:
        import sounddevice as sd
        sd.check_input_settings()
        audio_ok = True
    except Exception:
        audio_ok = False
    try:
        import faster_whisper
        whisper_ok = True
    except ImportError:
        whisper_ok = False
    return audio_ok and whisper_ok
