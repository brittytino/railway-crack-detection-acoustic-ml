"""
Checks the simulator-trained model against real recordings of corrugated track.

    python -m src.detection.check_real path/to/folder

The folder holds the four Run_*.mat files of the "Corrugation Database"
(https://zenodo.org/records/16569018, CC BY 4.0): one microphone inside a train on
2.5 km of track at 40 to 75 km/h. It has no ready-made labels, so vibration at the
axle box, in the 2 to 10 cm ripple range, ranks each 100 m of track instead.
"""

import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed
from scipy.io import loadmat
from scipy.signal import butter, sosfiltfilt
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

from src.detection.detector import SIMULATED_MODEL, RailDetector, load_model
from src.detection.features import SR

SECTION = 0.1  # km


def sections(path: Path):
    """Yields (position, axle vibration in dB, audio at SR) for each section of one run."""
    data = {k: np.squeeze(v) for k, v in loadmat(path).items() if k[0] != "_"}
    speed = int(path.stem.split("_")[1][:2]) / 3.6
    vib = sosfiltfilt(butter(4, [speed / 0.10, min(speed / 0.02, 1800)], "band", fs=4000, output="sos"), data["Vi_y"][:, 0])
    sound = sosfiltfilt(butter(6, 9000, fs=48000, output="sos"), data["So_y"])
    first, last = data["So_pks"].min(), data["So_pks"].max()
    for start in np.arange(first, last - SECTION, SECTION):
        heard = sound[(data["So_pks"] >= start) & (data["So_pks"] < start + SECTION)]
        felt = vib[(data["Vi_pks"] >= start) & (data["Vi_pks"] < start + SECTION)]
        if len(heard) < 48000 * 3 or len(felt) < 4000:
            continue
        times = np.arange(0, len(heard) / 48000, 1 / SR)
        yield start, 20 * np.log10(felt.std() + 1e-12), np.interp(times, np.arange(len(heard)) / 48000, heard)


def check(path: Path):
    detector, rows = RailDetector(load_model(SIMULATED_MODEL)), []
    for start, level, audio in sections(path):
        r = detector.analyze(audio)
        rows.append((start, level, r["defect_score"], r["class_scores"].get("Rail corrugation", 0.0),
                     {"healthy": 0, "defect": 1, "unsure": 2}[r["verdict"]]))
    return np.array(rows)


def main():
    paths = sorted(Path(sys.argv[1]).glob("Run_*.mat"))
    runs = Parallel(n_jobs=-1)(delayed(check)(p) for p in paths)
    rough = np.concatenate([r[:, 1] >= np.percentile(r[:, 1], 67) for r in runs])
    for path, r in zip(paths, runs):
        print(path.stem, f"rank correlation of corrugation score with axle vibration {spearmanr(r[:, 1], r[:, 3])[0]:.2f}")
    rows = np.concatenate(runs)
    print(f"{len(rows)} sections, {rough.sum()} in the roughest third of their run")
    for name, group in (("roughest third", rows[rough]), ("the rest", rows[~rough])):
        print(f"  {name}: {np.mean(group[:, 4] == 1):.0%} called a defect, {np.mean(group[:, 4] == 2):.0%} no verdict")
    print(f"ROC-AUC (0.5 is guessing): defect score {roc_auc_score(rough, rows[:, 2]):.2f}, "
          f"corrugation score {roc_auc_score(rough, rows[:, 3]):.2f}")


if __name__ == "__main__":
    main()
