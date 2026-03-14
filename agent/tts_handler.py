"""
tts_handler.py
Text-to-speech using Piper TTS (fast, local, Python 3.12 compatible).
  - Semi (male): en_US-ryan-medium
  - AiPA (female): en_US-amy-medium
Voice model files are downloaded on first use to %LOCALAPPDATA%\AipaSemi\voices\
Audio is played via sounddevice (cross-platform).
"""

import os
import wave
import threading
import tempfile
import urllib.request

import numpy as np

# Windows: %LOCALAPPDATA%\AipaSemi\voices
# Fallback for non-Windows (dev/testing): ~/.local/share/aipasemi/voices
if os.name == "nt":
    _local_app_data = os.environ.get("LOCALAPPDATA", os.path.expanduser("~\\AppData\\Local"))
    VOICES_DIR = os.path.join(_local_app_data, "AipaSemi", "voices")
else:
    VOICES_DIR = os.path.expanduser("~/.local/share/aipasemi/voices")

VOICES = {
    "male": {
        "name": "en_US-ryan-medium",
        "model_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium/en_US-ryan-medium.onnx",
        "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium/en_US-ryan-medium.onnx.json",
    },
    "female": {
        "name": "en_US-amy-medium",
        "model_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx",
        "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx.json",
    },
}

# Cached PiperVoice instances (one per voice)
_voice_cache: dict = {}
_tts_lock = threading.Lock()


def _ensure_voice_files(voice: str) -> tuple[str, str]:
    """Download voice model files if not present. Returns (model_path, config_path)."""
    os.makedirs(VOICES_DIR, exist_ok=True)
    info = VOICES.get(voice, VOICES["male"])
    model_path = os.path.join(VOICES_DIR, f"{info['name']}.onnx")
    config_path = os.path.join(VOICES_DIR, f"{info['name']}.onnx.json")

    if not os.path.exists(model_path):
        print(f"[TTS] Downloading {info['name']} voice model (~65MB)...")
        urllib.request.urlretrieve(info["model_url"], model_path)

    if not os.path.exists(config_path):
        urllib.request.urlretrieve(info["config_url"], config_path)

    return model_path, config_path


def _get_piper_voice(voice: str):
    """Load and cache a PiperVoice instance."""
    if voice not in _voice_cache:
        from piper import PiperVoice
        model_path, config_path = _ensure_voice_files(voice)
        _voice_cache[voice] = PiperVoice.load(model_path, config_path=config_path)
    return _voice_cache[voice]


def _write_wav(audio_chunks, sample_rate: int, tmp_path: str):
    """Write audio chunks from the new piper API to a WAV file."""
    first = audio_chunks[0]
    channels = getattr(first, "sample_channels", 1)
    sampwidth = getattr(first, "sample_width", 2)
    all_audio = b"".join(chunk.audio_int16_bytes for chunk in audio_chunks)
    with wave.open(tmp_path, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(sample_rate)
        wf.writeframes(all_audio)


def preload(voice: str = "male"):
    """Pre-load the TTS model in the background so first speak() is instant."""
    def _load():
        try:
            _get_piper_voice(voice)
            print(f"[TTS] {voice} voice pre-loaded.")
        except Exception as e:
            print(f"[TTS Preload Error] {e}")
    threading.Thread(target=_load, daemon=True).start()


# Pronunciation substitutions applied only to TTS audio (not displayed text).
# Keys are display names; values are phonetic spellings Piper pronounces correctly.
_PRONUNCIATIONS = {
    "Semi": "Sim-ee",
    "AiPA": "Eigh-puh",
}


def _apply_pronunciations(text: str) -> str:
    """Replace agent name spellings with phonetic equivalents for TTS."""
    for display, phonetic in _PRONUNCIATIONS.items():
        text = text.replace(display, phonetic)
    return text


def speak(text: str, voice: str = "male", blocking: bool = False):
    """
    Convert text to speech and play via sounddevice.
    voice: "male" (Semi) or "female" (AiPA)
    blocking: if True, wait for playback to finish
    """
    if not text or not text.strip():
        return
    text = _apply_pronunciations(text)

    def _run():
        with _tts_lock:
            try:
                import sounddevice as sd

                piper_voice = _get_piper_voice(voice)

                # New piper API: synthesize() returns Iterable[AudioChunk]
                chunks = list(piper_voice.synthesize(text))
                if not chunks:
                    return
                sample_rate = chunks[0].sample_rate
                channels = getattr(chunks[0], "sample_channels", 1)

                # Combine all audio data into a numpy array
                all_audio = b"".join(chunk.audio_int16_bytes for chunk in chunks)
                audio_array = np.frombuffer(all_audio, dtype=np.int16)

                if channels > 1:
                    audio_array = audio_array.reshape(-1, channels)

                # Play audio using sounddevice (blocking within this thread)
                sd.play(audio_array, samplerate=sample_rate)
                sd.wait()

            except Exception as e:
                print(f"[TTS Error] {e}")

    if blocking:
        _run()
    else:
        t = threading.Thread(target=_run, daemon=True)
        t.start()


def is_tts_available() -> bool:
    try:
        from piper import PiperVoice
        return True
    except ImportError:
        return False
