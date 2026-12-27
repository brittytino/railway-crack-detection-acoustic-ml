"""
Trains the bundled model for uploads on real recordings of rippled track.

    python -m src.detection.train_corrugation path/to/folder

The folder holds the four Run_*.mat files of the "Corrugation Database"
(https://zenodo.org/records/16569018, CC BY 4.0): one microphone inside a train on
2.5 km of track, at 40, 50, 60 and 75 km/h. Axle-box vibration in the 2 to 10 cm
ripple range labels the roughest third of each run "corrugation".

Every result in the report comes from a model that heard neither that stretch of
track (nor 100 m either side of it) nor that run. Also writes the website's two
real samples, with the separate model that judges them without having heard them.
"""

import json
import sys
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import soundfile as sf
from sklearn.metrics import roc_auc_score, roc_curve

from src.detection.check_real import SECTION, sections
from src.detection.detector import CORRUGATION, DEFAULT_MODEL, HELD_OUT_MODEL
from src.detection.features import SIGN_KEYS, SR, fluctuation
from src.detection.training import (FORMAT, Familiar, _fit, _predict, evaluate, feature_names, recording_features)
from src.preprocessing.noise_filter import NoiseFilter

CLASSES = ["healthy", "corrugation"]
WORDS = {"healthy": "Smoother rail", "corrugation": "Rippled rail"}
STRETCH = 5          # sections of 100 m
SAMPLE_STRETCH = 3   # the one kept from the model that judges the website's samples
SAMPLES = Path(__file__).resolve().parents[2] / "assets" / "samples"


def _read(path: Path):
    rows = []
    for start, level, audio in sections(path):
        clean = NoiseFilter(SR).bandpass_filter(audio, lowcut=300, highcut=8000)
        X = np.array([list(f.values()) for f in recording_features(audio)], dtype=np.float32)
        rows.append((path.stem, start, level, X, audio.astype(np.float32), fluctuation(clean)))
    return rows


def _best_cut(y, p):
    fpr, tpr, cuts = roc_curve(y, p)
    return float(np.clip(cuts[np.argmax(tpr - fpr)], 0.05, 0.95))


def _rescale(p, cut):
    return np.where(p < cut, 0.5 * p / cut, 0.5 + 0.5 * (p - cut) / (1 - cut))


def main():
    paths = sorted(Path(sys.argv[1]).glob("Run_*.mat"))
    rows = [r for part in joblib.Parallel(n_jobs=-1)(joblib.delayed(_read)(p) for p in paths) for r in part]
    run = np.array([r[0] for r in rows])
    level = np.array([r[2] for r in rows])
    X = [r[3] for r in rows]
    start = np.array([r[1] for r in rows])
    place = np.round((start - start.min()) / SECTION).astype(int)
    stretch = np.minimum(place // STRETCH, place.max() // STRETCH - (place.max() % STRETCH < STRETCH - 1))
    y = np.zeros(len(rows), int)
    for name in set(run):
        y[run == name] = level[run == name] >= np.percentile(level[run == name], 67)

    def away_from(b):
        inside = place[stretch == b]
        return (place < inside.min() - 1) | (place > inside.max() + 1)

    def held_out(b, name):
        test, learn = (stretch == b) & (run == name), away_from(b) & (run != name)
        model = _fit("ensemble", [X[i] for i in np.flatnonzero(learn)], y[learn])
        space = Familiar(np.concatenate([X[i] for i in np.flatnonzero(learn)]))
        return test, _predict(model, [X[i] for i in np.flatnonzero(test)])[:, 1], [space.distance(X[i]) for i in np.flatnonzero(test)]

    raw, scaled, far = np.zeros(len(y)), np.zeros(len(y)), np.zeros(len(y))
    for test, p, d in joblib.Parallel(n_jobs=-1)(joblib.delayed(held_out)(b, n) for b in np.unique(stretch) for n in np.unique(run)):
        raw[test], far[test] = p, d
    for b in np.unique(stretch):  # each stretch is judged with a cut chosen on the others
        scaled[stretch == b] = _rescale(raw[stretch == b], _best_cut(y[stretch != b], raw[stretch != b]))

    result = evaluate(np.c_[1 - scaled, scaled], y, 0.5, CLASSES)
    # The four runs cover the same track, so ranges resample places, not recordings.
    rng, draws = np.random.default_rng(0), []
    for _ in range(2000):
        pick = np.concatenate([np.flatnonzero(place == v) for v in rng.choice(np.unique(place), len(np.unique(place)))])
        t, s = y[pick] == 1, scaled[pick] >= 0.5
        if t.any() and (~t).any():
            draws.append((s[t].mean(), s[~t].mean(), (s == t).mean(), roc_auc_score(t, scaled[pick])))
    lo, hi = np.percentile(draws, [2.5, 97.5], axis=0)
    for i, key in enumerate(("caught", "false_alarms", "accuracy", "roc_auc")):
        result[key + "_range"] = [float(lo[i]), float(hi[i])]

    names = feature_names()

    def bundle(keep):
        idx = np.flatnonzero(keep)
        model = _fit("ensemble", [X[i] for i in idx], y[idx])
        smooth = np.concatenate([X[i] for i in idx if y[i] == 0])
        weight = np.mean([m.get_feature_importance() for m in model.models if m.model_type != "svm"], axis=0)
        top = np.argsort(weight)[::-1][:12]
        return {
            "format": FORMAT, "model": model, "classes": CLASSES, "names": WORDS, "features": names,
            "threshold": _best_cut(y[idx], raw[idx]), "space": Familiar(np.concatenate([X[i] for i in idx])),
            # Turns away 5% of real recordings, and all but about 1 in 40 simulated trackside trains.
            "familiar_limit": float(np.percentile(far, 95)),
            "healthy_ranges": {k: [float(v) for v in np.percentile(smooth[:, names.index(k)], [5, 95])] for k in SIGN_KEYS},
            "report": {"source": CORRUGATION, "model": "ensemble", "trained": date.today().isoformat(),
                       "training_recordings": len(idx), "features": len(names), "test": result, "classes": CLASSES,
                       "importance": [[names[i], float(weight[i])] for i in top]},
        }

    DEFAULT_MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle(np.ones(len(y), bool)), DEFAULT_MODEL, compress=("xz", 3))
    joblib.dump(bundle(away_from(SAMPLE_STRETCH)), HELD_OUT_MODEL, compress=("xz", 3))

    print({k: result[k] for k in ("recordings", "defective", "caught", "caught_range", "false_alarms", "false_alarms_range",
                                  "accuracy", "roc_auc", "roc_auc_range", "confusion")})
    print("AUC before the cut", round(roc_auc_score(y, raw), 3), "| least fluctuation", round(min(r[5] for r in rows), 2))

    # Clear examples: same run, the most and least confident correct calls in the kept-out stretch.
    from src.detection.detector import RailDetector, load_model
    judge, best = RailDetector(load_model(HELD_OUT_MODEL)), None
    for name in np.unique(run):
        here = [(i, judge.analyze(rows[i][4].astype(float))) for i in np.flatnonzero((stretch == SAMPLE_STRETCH) & (run == name))]
        for i, r in here:
            print(name, f"km {start[i]:.1f}", "rough" if y[i] else "smoother", r["verdict"], round(r["defect_score"], 2))
        rough = max(((r["defect_score"], i) for i, r in here if y[i] and r["verdict"] == "defect"), default=None)
        smooth = min(((r["defect_score"], i) for i, r in here if not y[i] and r["verdict"] == "healthy"), default=None)
        if rough and smooth and (best is None or rough[0] - smooth[0] > best[0]):
            best = (rough[0] - smooth[0], rough[1], smooth[1])
    facts = {}
    for label, i in (("rippled", best[1]), ("smoother", best[2])):
        audio = rows[i][4] / np.abs(rows[i][4]).max() * 0.8
        sf.write(SAMPLES / f"track_{label}.ogg", audio, SR)
        facts[label] = {"km": round(float(start[i]), 1), "speed": int(run[i].split("_")[1][:2]),
                        "seconds": round(len(audio) / SR, 1), "axle_db": round(float(level[i]), 1)}
        print("sample", label, run[i], f"km {start[i]:.2f}", f"{len(audio) / SR:.1f} s", f"axle {level[i]:.1f} dB")

    (SAMPLES / "track.json").write_text(json.dumps(facts, indent=1) + "\n")


if __name__ == "__main__":
    main()
