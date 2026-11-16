"""
CarsonVoice beta — hold PTT hotkey, speak, release → Whisper → phraseology → CarsonVoice.cmd
"""
from __future__ import annotations

import json
import queue
import sys
import threading
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
# Embeddable Python ._pth isolates sys.path to runtime\; keep local modules importable.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def resolve_path(base: Path, rel: str | None) -> Path:
    if not rel:
        return base
    p = Path(rel)
    if not p.is_absolute():
        p = (base / p).resolve()
    return p


class VoiceApp:
    def __init__(self) -> None:
        self.cfg = load_json(ROOT / "config.json")
        self.phrase = load_json(ROOT / "phraseology.json")
        self.plugin_dir = resolve_path(ROOT, self.cfg.get("plugin_dir"))
        self.airlines_file = resolve_path(ROOT, self.cfg.get("airlines_file"))
        self.sample_rate = int(self.cfg.get("sample_rate", 16000))
        self.channels = int(self.cfg.get("channels", 1))
        self.ptt_hotkey = str(self.cfg.get("ptt_hotkey", "right ctrl"))
        self.save_wav = bool(self.cfg.get("save_wav", True))
        self.language = self.cfg.get("language") or "en"
        self.device = self.cfg.get("device")

        self.records_dir = ROOT / "records"
        self.wav_dir = self.records_dir / "wav"
        self.records_dir.mkdir(parents=True, exist_ok=True)
        self.wav_dir.mkdir(parents=True, exist_ok=True)

        from airlines import load_airline_maps
        from parser import parse_phrase

        self.parse_phrase = parse_phrase
        self.telephony_to_icao, self.icao_codes = load_airline_maps(self.airlines_file)
        print(f"[CarsonVoice] airlines: {len(self.icao_codes)} ICAO, "
              f"{len(self.telephony_to_icao)} telephony  ({self.airlines_file})")
        print(f"[CarsonVoice] plugin_dir: {self.plugin_dir}")
        print(f"[CarsonVoice] PTT hold: {self.ptt_hotkey}")

        model_name = str(self.cfg.get("whisper_model", "base"))
        print(f"[CarsonVoice] loading Whisper model '{model_name}'…")
        from faster_whisper import WhisperModel

        self.model = WhisperModel(model_name, device="cpu", compute_type="int8")
        print("[CarsonVoice] model ready.")

        self._recording = False
        self._frames: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._jobs: queue.Queue = queue.Queue()
        self._stream = None
        self._sd = None

    def _append_record(self, row: dict) -> None:
        day = datetime.now().strftime("%Y%m%d")
        path = self.records_dir / f"voice_{day}.jsonl"
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(
            f"[record] {path.name}: ok={row.get('ok')} kind={row.get('kind')} "
            f"raw={row.get('raw')!r} fail={row.get('failReason')!r}"
        )

    def _write_cmd(self, action: str) -> None:
        cmd_path = self.plugin_dir / "CarsonVoice.cmd"
        self.plugin_dir.mkdir(parents=True, exist_ok=True)
        with cmd_path.open("a", encoding="ascii", errors="ignore") as f:
            f.write(action.strip() + "\n")
        print(f"[cmd] wrote → {cmd_path}: {action}")

    def _audio_callback(self, indata, frames, time_info, status) -> None:  # noqa: ANN001
        if status:
            print(f"[audio] {status}", file=sys.stderr)
        if not self._recording:
            return
        with self._lock:
            self._frames.append(indata.copy())

    def _start_stream(self) -> None:
        import sounddevice as sd

        self._sd = sd
        in_dev = self.device if self.device is not None else sd.default.device[0]
        try:
            info = sd.query_devices(in_dev)
            name = info.get("name") if isinstance(info, dict) else str(info)
        except Exception as ex:  # noqa: BLE001
            name = f"err:{ex}"
        print(f"[CarsonVoice] input device: {in_dev} ({name})")
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="float32",
            device=self.device,
            callback=self._audio_callback,
        )
        self._stream.start()

    def _ptt_down(self) -> None:
        if self._recording:
            return
        with self._lock:
            self._frames = []
            self._recording = True
        print("\n[PTT] DOWN — listening…")

    def _ptt_up(self) -> None:
        if not self._recording:
            return
        with self._lock:
            self._recording = False
            frames = list(self._frames)
            self._frames = []
        print("[PTT] UP — processing…")
        if not frames:
            print("[PTT] no audio captured")
            return
        audio = np.concatenate(frames, axis=0).reshape(-1)
        dur = float(audio.size) / float(self.sample_rate)
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        rms = float(np.sqrt(np.mean(audio * audio))) if audio.size else 0.0
        print(f"[PTT] audio {dur:.2f}s peak={peak:.4f} rms={rms:.4f}")
        if audio.size < int(self.sample_rate * 0.25):
            print("[PTT] too short, ignored")
            return
        self._jobs.put(audio)

    def _save_wav(self, audio: np.ndarray) -> str | None:
        if not self.save_wav:
            return None
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        path = self.wav_dir / f"{ts}.wav"
        pcm = np.clip(audio, -1.0, 1.0)
        pcm_i16 = (pcm * 32767.0).astype(np.int16)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(pcm_i16.tobytes())
        return str(path)

    def _transcribe(self, audio: np.ndarray) -> str:
        pcm = np.ascontiguousarray(np.clip(audio, -1.0, 1.0).astype(np.float32).reshape(-1))
        peak = float(np.max(np.abs(pcm))) if pcm.size else 0.0
        if 1e-5 < peak < 0.25:
            pcm = np.clip(pcm / peak * 0.8, -1.0, 1.0)
        segments, _info = self.model.transcribe(
            pcm,
            language=self.language,
            beam_size=5,
            vad_filter=False,
            initial_prompt=(
                "Airline callsign startup approved pushback colour red blue. "
                "Taxi via hold short of holding point runway zero seven right "
                "two five left center."
            ),
        )
        parts = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]
        return " ".join(parts).strip()

    def _process(self, audio: np.ndarray) -> None:
        wav_path = self._save_wav(audio)
        try:
            raw = self._transcribe(audio)
        except Exception as ex:  # noqa: BLE001
            self._append_record({
                "ts": datetime.now().isoformat(timespec="seconds"),
                "raw": "",
                "filtered": "",
                "callsign": None,
                "colour": None,
                "ok": False,
                "failReason": f"stt_error:{ex}",
                "action": None,
                "kind": None,
                "wav": wav_path,
            })
            return

        result = self.parse_phrase(
            raw,
            fillers=list(self.phrase.get("fillers") or []),
            telephony_to_icao=self.telephony_to_icao,
            icao_codes=self.icao_codes,
            colours=list(self.phrase.get("colours") or ["red", "blue"]),
            phrase_corrections=list(self.phrase.get("phrase_corrections") or []),
            telephony_aliases=dict(self.phrase.get("telephony_aliases") or {}),
            fuzzy_cutoff=float(self.phrase.get("fuzzy_telephony_cutoff") or 0.58),
            fuzzy_strict=float(self.phrase.get("fuzzy_telephony_strict") or 0.78),
        )
        self._append_record({
            "ts": datetime.now().isoformat(timespec="seconds"),
            "raw": raw,
            "filtered": result.filtered,
            "callsign": result.callsign,
            "colour": result.colour,
            "ok": result.ok,
            "failReason": result.fail_reason,
            "action": result.action,
            "kind": result.kind,
            "scratch": result.scratch,
            "corrections": result.corrections,
            "wav": wav_path,
        })
        print(f"[STT] raw={raw!r}")
        print(
            f"[parse] ok={result.ok} kind={result.kind} filtered={result.filtered!r} "
            f"cs={result.callsign} colour={result.colour} scratch={result.scratch!r} "
            f"fail={result.fail_reason} corr={result.corrections}"
        )
        if result.ok and result.action:
            self._write_cmd(result.action)

    def _worker(self) -> None:
        while True:
            audio = self._jobs.get()
            try:
                self._process(audio)
            except Exception as ex:  # noqa: BLE001
                print(f"[worker] error: {ex}", file=sys.stderr)
            finally:
                self._jobs.task_done()

    def run(self) -> None:
        import keyboard

        threading.Thread(target=self._worker, daemon=True).start()
        self._start_stream()

        print("\n=== CarsonVoice BETA ===")
        print(f"Hold [{self.ptt_hotkey}] to talk, release to recognise.")
        print("Push: (callsign) startup approve, pushback colour red|blue")
        print("Taxi: (callsign) taxi (twy…) holdshort of (twy)")
        print("      (callsign) taxi (twy…) holdingpoint runway 07R|07C|…")
        print("Records: ", self.records_dir)
        print("Ctrl+C to quit.\n")

        keyboard.on_press_key(self.ptt_hotkey, lambda _: self._ptt_down(), suppress=False)
        keyboard.on_release_key(self.ptt_hotkey, lambda _: self._ptt_up(), suppress=False)

        try:
            while True:
                time.sleep(0.25)
        except KeyboardInterrupt:
            print("\n[CarsonVoice] bye")
        finally:
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()


def _acquire_single_instance() -> object | None:
    """Named mutex so plugin auto-start does not spawn duplicates."""
    if sys.platform != "win32":
        return None
    import ctypes

    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, False, "Local\\CARSON_TANG_CarsonVoice_Beta")
    if not mutex:
        return None
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(mutex)
        print("[CarsonVoice] already running — exit.", file=sys.stderr)
        sys.exit(0)
    return mutex


def main() -> None:
    mutex = _acquire_single_instance()
    try:
        VoiceApp().run()
    except PermissionError:
        print(
            "ERROR: keyboard hook needs Administrator (or run from elevated terminal).",
            file=sys.stderr,
        )
        sys.exit(1)
    finally:
        if mutex is not None and sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
