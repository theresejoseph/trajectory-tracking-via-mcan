"""Headless replication of the experiments of the MCAN paper (IROS 2023).

Usage: python docker/run_demo.py [bundled|table1|sweep|simulator|ga] [dataset ...]

  bundled    Table I computed from the trajectories stored in Results/
  table1     simulates the 47 trajectories of Table I again (default); dataset
             names (Tokyo NewYork Brisbane Berlin Kitti) restrict it to those rows
  sweep      Fig. 3, error against the velocity range on Berlin path 0
  simulator  runs the vehicle simulator and compares with the stored files
  ga         Fig. 8, both genetic algorithm runs with the paper's settings

The networks are the unmodified functions of Scripts/CAN.py. The settings are
those of Scripts/SelectiveMultiScalewithWraparound2D.py, which cannot be
imported because it starts an experiment on import.
"""
import multiprocessing
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Scripts"))
import CAN  # noqa: E402

JOBS = int(os.environ.get("DEMO_JOBS", "3"))
SCALES = {"Single": ([1], 200), "Multi": ([0.25, 1, 4, 16], 100)}
VELOCITIES = ROOT / "Datasets" / "CityScaleSimulatorVelocities"

# dataset: (number of trajectories, seed factor, input file prefix)
DATASETS = {
    "Tokyo": (4, 2, "Tokyo/Japan"),
    "NewYork": (7, 4, "NewYork/NYC"),
    "Brisbane": (7, 3, "Brisbane/Brisbane"),
    "Berlin": (18, 1, "Berlin/BerlineEnvPath"),
    "Kitti": (11, None, None),
}
# Table I, ATE per metre: mean and standard deviation
PAPER = {
    ("Tokyo", "Single"): (1.093, 0.110), ("Tokyo", "Multi"): (0.068, 0.010),
    ("NewYork", "Single"): (0.893, 0.137), ("NewYork", "Multi"): (0.070, 0.028),
    ("Brisbane", "Single"): (0.934, 0.102), ("Brisbane", "Multi"): (0.070, 0.019),
    ("Berlin", "Single"): (0.896, 0.166), ("Berlin", "Multi"): (0.046, 0.021),
    ("Kitti", "Single"): (0.136, 0.138), ("Kitti", "Multi"): (0.041, 0.026),
}


def load_inputs(dataset, index):
    """Speeds and angular velocities as the authors' script prepares them."""
    if dataset == "Kitti":
        return np.load(ROOT / "Datasets/kittiVelocities" / f"kittiVels_{index:02d}.npy")
    _, seed_factor, prefix = DATASETS[dataset]
    with np.load(VELOCITIES / f"{prefix}{index}.npz") as data:
        ang_vel = data["angVel"]
        steps = min(len(data["speeds"]), 1000)
    np.random.seed(index * seed_factor)
    return np.random.uniform(0, 20, steps), ang_vel


def bundled_file(dataset, kind, index):
    name = "TestingTracksfromGTpose_" if dataset == "Kitti" else "TestingTrackswithSpeeds0to20_Path"
    return ROOT / "Results" / dataset / f"CAN_Experiment_Output_{kind}" / f"{name}{index}.npy"


def distance(dataset, index, steps):
    """Distance used by the authors: all speeds (Kitti) or one per output step."""
    if dataset == "Kitti":
        return float(np.sum(load_inputs(dataset, index)[0]))
    np.random.seed(index * DATASETS[dataset][1])
    return float(np.sum(np.random.uniform(0, 20, steps)))


def ate_per_metre(track, dataset, index):
    x_can, y_can, x_true, y_true = track[:4]
    return CAN.errorTwoCoordinateLists(x_true, y_true, x_can, y_can) / distance(dataset, index, len(x_can))


def simulate(job):
    dataset, kind, index, out_dir = job
    speeds, ang_vel = load_inputs(dataset, index)
    scales, neurons = SCALES[kind]
    out_file = Path(out_dir) / f"{dataset}_{kind}_{index}.npy"
    start = time.time()
    CAN.headDirectionAndPlaceNoWrapNet(scales, speeds, ang_vel, str(out_file), N=neurons, printing=False)
    track = np.load(out_file)
    stored = np.load(bundled_file(dataset, kind, index))
    return (dataset, kind, index, ate_per_metre(track, dataset, index),
            ate_per_metre(stored, dataset, index),
            float(np.max(np.abs(track[:2] - stored[:2]))), time.time() - start)


def quiet_worker():
    """The library prints a progress bar per trajectory; drop it in the workers."""
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")


def judge(errors):
    """errors[(dataset, kind)] = list of ATE per metre. Returns True on PASS."""
    passed = True
    print("[demo] ATE per metre        paper            this run        limit   ")
    for key in errors:
        mean, std = PAPER[key]
        ours = float(np.mean(errors[key]))
        limit = max(0.1 * mean, 0.005)
        good = abs(ours - mean) <= limit
        passed &= good
        print(f"[demo] {key[0]:9s}{key[1]:7s} {mean:.3f} +- {std:.3f}   {ours:.4f} +- "
              f"{np.std(errors[key]):.4f}  +-{limit:.3f}  {'ok' if good else 'OUTSIDE'}")
    for dataset in dict.fromkeys(key[0] for key in errors):
        single, multi = (np.mean(errors[dataset, kind]) for kind in ("Single", "Multi"))
        passed &= bool(multi < single)
        print(f"[demo] {dataset:9s}single-scale / multiscale = {single / multi:.1f}")
    return passed


def run_bundled(_out_dir):
    return judge({(d, k): [ate_per_metre(np.load(bundled_file(d, k, i)), d, i)
                           for i in range(DATASETS[d][0])] for d, k in PAPER})


def run_table1(out_dir):
    chosen = sys.argv[2:] or list(DATASETS)
    if not set(chosen) <= set(DATASETS):
        sys.exit(__doc__)
    errors = {key: [] for key in PAPER if key[0] in chosen}
    jobs = [(d, k, i, str(out_dir)) for d, k in errors for i in range(DATASETS[d][0])]
    # longest first, so that the workers finish together
    jobs.sort(key=lambda j: -len(load_inputs(j[0], j[2])[0]) * (3 if j[1] == "Single" else 1))
    largest = 0.0
    with multiprocessing.Pool(JOBS, initializer=quiet_worker) as pool:
        for d, k, i, ours, stored, gap, seconds in pool.imap_unordered(simulate, jobs, chunksize=1):
            errors[d, k].append(ours)
            largest = max(largest, gap)
            print(f"[demo] {d:9s}{k:7s}{i:3d}  ATE/m {ours:.4f}  bundled {stored:.4f}  "
                  f"largest position difference {gap:.3g} m  ({seconds:.0f} s)")
    print(f"[demo] largest position difference from the bundled trajectories: {largest:.3g} m")
    plot_table1(out_dir, chosen)
    return judge(errors)


def plot_table1(out_dir, chosen):
    for dataset in chosen:
        count = DATASETS[dataset][0]
        fig, axes = plt.subplots(2, count, figsize=(2 * count, 4), squeeze=False)
        for row, kind in enumerate(SCALES):
            for i in range(count):
                x_can, y_can, x_true, y_true = np.load(Path(out_dir) / f"{dataset}_{kind}_{i}.npy")[:4]
                axes[row, i].plot(x_can, y_can, "b-" if kind == "Single" else "m-", lw=0.8)
                axes[row, i].plot(x_true, y_true, "g--", lw=0.8)
                axes[row, i].axis("equal")
                axes[row, i].tick_params(labelsize=5)
                axes[row, i].set_title(f"{kind} {i}", fontsize=6)
        fig.tight_layout()
        fig.savefig(Path(out_dir) / f"{dataset}.png", dpi=120)
        plt.close(fig)


def sweep_point(job):
    kind, speeds, ang_vel = job
    scales, neurons = SCALES[kind]
    return CAN.headDirectionAndPlaceNoWrapNet(scales, speeds, ang_vel, None, N=neurons,
                                              returnTypes="Error", printing=False)


def run_sweep(out_dir):
    """mutliVs_single() of the authors: Berlin path 0, speeds in [0, i], i = 1..20."""
    with np.load(VELOCITIES / "Berlin/BerlineEnvPath0.npz") as data:
        ang_vel = data["angVel"]
    rng = np.random.RandomState(0)  # the authors set no seed here
    speeds = [rng.uniform(0, i, min(len(ang_vel), 500)) for i in range(1, 21)]
    jobs = [(kind, v, ang_vel) for v in speeds for kind in SCALES]
    with multiprocessing.Pool(JOBS, initializer=quiet_worker) as pool:
        ours = np.array(pool.map(sweep_point, jobs, chunksize=1)).reshape(20, 2)
    stored = np.load(ROOT / "Results/Berlin/MultivsSingleErrors_Path0.npy")
    np.save(Path(out_dir) / "sweep.npy", ours)
    print("[demo] max speed   single  multi [m]   bundled single  multi [m]")
    for i in range(20):
        print(f"[demo] {i + 1:6d} {ours[i, 0]:11.1f} {ours[i, 1]:6.1f} {stored[i, 0]:15.1f} {stored[i, 1]:8.1f}")
    top = np.arange(1, 21)
    for name, table in (("this run", ours), ("bundled", stored)):
        slopes = [np.polyfit(top, table[:, c], 1)[0] for c in (0, 1)]
        print(f"[demo] slope, {name}: single {slopes[0]:.1f}, multi {slopes[1]:.1f} m per m/s")
    return bool(np.all(ours[4:, 1] < ours[4:, 0]))


def run_simulator(out_dir):
    """Runs TestEnvironmentPathPlanning.py in a copy and compares its output."""
    work = Path(out_dir) / "simulator"
    for part in ("Scripts", "Datasets"):
        shutil.copytree(ROOT / part, work / part, dirs_exist_ok=True)
    made = work / "Datasets/CityScaleSimulatorVelocities/Test"
    for old in made.glob("*.npz"):
        old.unlink()
    subprocess.run([sys.executable, "Scripts/TestEnvironmentPathPlanning.py"], cwd=work, check=True)
    worst = 0.0
    stored_files = sorted((VELOCITIES / "Test").glob("*.npz"))
    for stored_file in stored_files:
        with np.load(stored_file) as stored, np.load(made / stored_file.name) as new:
            for key in ("speeds", "angVel", "truePos"):
                if stored[key].shape != new[key].shape:
                    print(f"[demo] {stored_file.name} {key}: {new[key].shape}, stored {stored[key].shape}")
                    return False
                worst = max(worst, float(np.max(np.abs(stored[key] - new[key]))))
    print(f"[demo] simulator: {len(stored_files)} drives, largest difference from the stored files {worst:.3g}")
    return worst < 1e-6


def run_ga(out_dir):
    """runGA() of the authors with a seed and DEMO_JOBS processes instead of 12."""
    import random

    import scienceplots  # noqa: F401  registers the plot styles the script asks for
    import SimpleGA_multiscale_dynamics as ga
    print(f"[demo] SciencePlots styles from {Path(scienceplots.__file__).name}")
    stages = {
        "1D": (ga.headDirectionFitness, [[1, 20], [1, 20], [0.05, 4], [0, 0.1], [1, 2]], 200, "TuningHeadDirection1"),
        "2D": (ga.attractorGridcell_fitness, [[1, 10], [1, 10], [0, 1], [0, 0.005], [1, 2]], 50, "TuningMultiscale1"),
    }
    better = True
    for dim, (fitness, ranges, steps, name) in stages.items():
        random.seed(0)
        np.random.seed(0)
        speeds = np.random.uniform(0, 5 if dim == "1D" else 4, steps)
        angles = np.random.uniform(-45, 45, steps) if dim == "1D" else np.arange(0, 360, 360 // steps)
        out_file = Path(out_dir) / f"{name}.npy"
        start = time.time()
        ga.GeneticAlgorithm(20, 24, str(out_file), fitness, ranges, [0.25, 1, 4, 16], angles, speeds,
                            dim=dim, numProcess=JOBS).implimentGA()
        ours = np.load(out_file)
        stored = np.load(ROOT / "Results/GA_Results" / f"{name}.npy")
        print(f"[demo] {dim} tuning, {time.time() - start:.0f} s")
        for label, table in (("this run", ours), ("bundled", stored)):
            best = table[:, 0, -1]
            print(f"[demo]   {label}: best fitness per generation {np.round(best, 1).tolist()}")
            print(f"[demo]   {label}: best genome {np.round(table[-1, 0, :-1], 5).tolist()}")
        better &= bool(ours[-1, 0, -1] >= ours[0, 0, -1])
    return better


STAGES = {"bundled": run_bundled, "table1": run_table1, "sweep": run_sweep,
          "simulator": run_simulator, "ga": run_ga}


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "table1"
    if stage not in STAGES:
        sys.exit(__doc__)
    out_dir = Path(os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="mcan_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    start = time.time()
    passed = STAGES[stage](out_dir)
    print(f"[demo] stage {stage}: {time.time() - start:.0f} s, files in {out_dir}")
    print(f"[demo] RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
