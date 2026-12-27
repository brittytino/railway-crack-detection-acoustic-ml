"""
Regenerates web/static/data/signal.json, the real measurements behind the
"From sound to score" section, and hero.json for the hero. Run from the project root:

    python -m web.tools.build_signal
"""

import json
from pathlib import Path

import librosa
import numpy as np

from config.settings import N_FFT, SAMPLE_RATE
from src.preprocessing.audio_loader import AudioLoader
from src.detection.detector import HELD_OUT_MODEL
from web.analysis import analyze, envelope

ROOT = Path(__file__).resolve().parents[2]
COLUMNS = 162  # divisible by the six signs


def main():
    samples = ROOT / "assets" / "samples"
    path = samples / "track_rippled.ogg"
    audio, sr = AudioLoader(SAMPLE_RATE, None).load(str(path))
    level = np.abs(librosa.stft(audio, n_fft=N_FFT)).mean(axis=1)
    db = librosa.amplitude_to_db(level, ref=np.max)
    spectrum = np.array([c.max() for c in np.array_split((db + 60) / 60, COLUMNS)]).clip(0.02, 1)
    result = analyze(path, path.name, HELD_OUT_MODEL)
    out = {
        "file": path.name,
        "duration": round(result["duration"], 2),
        "raw": envelope(audio, COLUMNS).astype(float).round(3).tolist(),
        "spectrum": spectrum.astype(float).round(3).tolist(),
        "nyquist": sr / 2,
        "signs": result["signs"],
        "probability": result["defect_score"],
    }
    target = ROOT / "web" / "static" / "data" / "signal.json"
    facts = json.loads((samples / "track.json").read_text())
    for name in facts:  # the two stretches shown in the hero
        clip = samples / f"track_{name}.ogg"
        facts[name]["score"] = analyze(clip, clip.name, HELD_OUT_MODEL)["defect_score"]
        facts[name]["wave"] = envelope(AudioLoader(SAMPLE_RATE, None).load(str(clip))[0], 96).astype(float).round(3).tolist()
    (ROOT / "web" / "static" / "data" / "hero.json").write_text(json.dumps(facts, separators=(",", ":")))
    target.write_text(json.dumps(out, separators=(",", ":")))
    print(f"Wrote {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
