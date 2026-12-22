---
venue: IROS
year: 2023
repo: theresejoseph__Trajectory_Tracking_via_MCAN
url: https://github.com/theresejoseph/Trajectory_Tracking_via_MCAN
commit: ed48954
paper: "Trajectory Tracking via Multiscale Continuous Attractor Networks (T. Joseph, T. Fischer, M. Milford), DOI 10.1109/IROS55552.2023.10341938, arXiv 2308.00257"
languages: Python
ros: none
upstream_docker: none
replication_files: Dockerfile, docker/requirements.txt, docker/run_demo.py, docker/fractional_shift.patch
base_image: python:3.10-slim-bookworm
gpu_required: "no"
data: "bundled: 36 city trajectories (speeds redrawn from the authors' seeds), 11 Kitti sequences as speeds from the ground-truth poses, and the authors' output trajectories"
demo: simulates the 47 trajectories of Table I with the single-scale and the multiscale network and compares the ten means with the paper; other stages for Fig. 3, Fig. 8 and the vehicle simulator
run_command: docker build -t mcan:demo . && docker run --rm mcan:demo
result: success
result_detail: "all ten means of Table I within the criterion: multiscale 0.0683/0.0705/0.0700/0.0462/0.0415 (paper 0.068/0.070/0.070/0.046/0.041), single-scale 1.093/0.893/0.934/0.896/0.137 (paper 1.093/0.893/0.934/0.896/0.136) for Tokyo/New York/Brisbane/Berlin/Kitti; 86 of 94 trajectories equal the bundled ones to rounding, the other 8 (all Kitti) are explained"
fixes: package versions of 2023 pinned; headless driver written because the experiment script runs on import; no upstream file changed; a one-line patch for a regression in fractional_shift is provided but not applied in the image
image_size: 1.03 GB
build_minutes: 1
work_minutes: 137
date: "2026-12-22"
---

## Summary

MCAN tracks a position by feeding speed and heading into continuous attractor networks at four spatial scales. The repository contains the code, the input velocities and the authors' output trajectories, so Table I can be checked twice: from the stored outputs and by simulating everything again.

Both agree with the paper. The stored outputs give all ten means and standard deviations of Table I. The new simulation gives the same means to within 0.0016, and 86 of the 94 trajectories are identical to the stored ones to within 4e-12 m. The other eight are Kitti runs, and I traced them to two causes: a small regression introduced in `CAN.py` after the paper, and five stored single-scale files made with a smaller network than the paper states. Neither changes the conclusion of the paper.

## Repository

- `Scripts/CAN.py`: the networks; the tuned parameters are constants (lines 475 and 530).
- `Scripts/SelectiveMultiScalewithWraparound2D.py`: the experiments, chosen by commenting lines in and out. It starts the Kitti single-scale experiment on import and overwrites `Results/`.
- `Scripts/SimpleGA_multiscale_dynamics.py`: genetic algorithm. `Scripts/TestEnvironmentPathPlanning.py`: vehicle simulator. `Scripts/GeospatialRoadMaps.py`: map images from OpenStreetMap.
- `Scripts/CAN_SLAM.py` imports `continous_attractor_network`, which is not in the repository.
- No requirements file, no Dockerfile. Weights are fixed: there is no network training.

## Steps

1. **Paper.** arXiv 2308.00257; Table I read from the text and from the page image.
2. **Evaluator check on the authors' outputs**, before any simulation. The authors' `errorTwoCoordinateLists` divided by the distance gives all ten entries of Table I, mean and standard deviation, from the files in `Results/`.
3. **Pass criterion**, written at 05:01 before the first simulation and not changed:

   Target: Table I, "Comparison of ATE per meter", all ten means (Tokyo, New York, Brisbane, Berlin, Kitti; single-scale and multiscale).

   - Every trajectory is simulated again with the unmodified CAN.py, the bundled input velocities, and the settings of SelectiveMultiScalewithWraparound2D.py (seeds, scales, 100x100x4 and 200x200 neurons, first 1000 steps for the cities, whole sequences for Kitti).
   - Metric = the authors' errorTwoCoordinateLists divided by the distance travelled, then the mean over the trajectories of a dataset.
   - PASS if all ten means are within 10 % of Table I, or within 0.005 if that is wider, and the multiscale mean is below the single-scale mean on every dataset. Otherwise FAIL.
   - Reported but not judged: standard deviations, difference per trajectory from the bundled outputs, the velocity sweep of Fig. 3, the genetic algorithm of Fig. 8, the vehicle simulator.

4. **Build.** Two attempts failed on my own version pins (`easy-trilateration==0.1.7` does not exist; `roboticstoolbox-python 1.0.3 depends on spatialmath-python~=1.0.0`). The third worked.
5. **Full run**: PASS, 3330 s with 3 processes on a shared host. A second run of the Kitti and Tokyo rows in the final image gave bit-identical trajectories; the other three rows were run once. Between the two, `run_demo.py` only gained the option to select rows.
6. **Why eight Kitti trajectories differ from the stored ones.** The means pass anyway, but the differences reach 101 m (single-scale, sequence 8).
   - Not round-off: other BLAS kernels and NumPy without SIMD reproduce my run to 1e-13 m on three of them.
   - *Regression in `CAN.py`.* The stored files are from July 2023. Commit `0fbcac1` (October 2023) rewrote `fractional_shift`. When the row shift has no fractional part, for example when driving exactly along x, line 198 `M_new=M` discards the column shift computed just before; the July code added both. With `M_new += M` (`docker/fractional_shift.patch`), sequence 0 (both scales) and sequence 6 multiscale match the stored files to 1e-13 m, and all eleven multiscale Kitti runs give the paper's 0.041 ± 0.026. The July code itself gives the same result on multiscale 6.
   - *Network size.* Single-scale sequences 6 to 10 still differed. With 100x100 neurons instead of 200x200 and the same patch they match the stored files to about 1e-13 m. So those five stored files, which are part of the published 0.136, come from a 100x100 network; the paper states 200x200. In the upstream history they are older (commit `4c36b7a`, 25 July) than the rest (`ae2a745`, 27 July). In the script of 25 July the Kitti function passes no network size, so `CAN.py` uses its default, `N=100`; the 200x200 setting for the Kitti single-scale runs appears in the script of 27 July. With 200x200 throughout and the patch, the mean is 0.1374.
7. **Fig. 3, Fig. 8 and the simulator**, see below.

## Result

Output of the full run:

```
[demo] largest position difference from the bundled trajectories: 101 m
[demo] ATE per metre        paper            this run        limit   
[demo] Tokyo    Single  1.093 +- 0.110   1.0932 +- 0.1099  +-0.109  ok
[demo] Tokyo    Multi   0.068 +- 0.010   0.0683 +- 0.0102  +-0.007  ok
[demo] NewYork  Single  0.893 +- 0.137   0.8927 +- 0.1370  +-0.089  ok
[demo] NewYork  Multi   0.070 +- 0.028   0.0705 +- 0.0277  +-0.007  ok
[demo] Brisbane Single  0.934 +- 0.102   0.9337 +- 0.1022  +-0.093  ok
[demo] Brisbane Multi   0.070 +- 0.019   0.0700 +- 0.0193  +-0.007  ok
[demo] Berlin   Single  0.896 +- 0.166   0.8965 +- 0.1661  +-0.090  ok
[demo] Berlin   Multi   0.046 +- 0.021   0.0462 +- 0.0212  +-0.005  ok
[demo] Kitti    Single  0.136 +- 0.138   0.1373 +- 0.1375  +-0.014  ok
[demo] Kitti    Multi   0.041 +- 0.026   0.0415 +- 0.0252  +-0.005  ok
[demo] RESULT: PASS
```

Kitti trajectories that differ from the stored ones (ATE per metre):

| Run | Stored | Repository as it is | With the patch | Patch and 100x100 |
| --- | --- | --- | --- | --- |
| Single 0 | 0.0447 | 0.0447 (1.84 m) | 0.0447 (equal) | - |
| Multi 0 | 0.0165 | 0.0167 (1.79 m) | 0.0165 (equal) | - |
| Multi 6 | 0.0257 | 0.0326 (15.7 m) | 0.0257 (equal) | - |
| Single 6 | 0.0850 | 0.0846 (1.83 m) | 0.0850 (0.90 m) | equal |
| Single 7 | 0.0957 | 0.0957 (0.91 m) | 0.0957 (0.91 m) | equal |
| Single 8 | 0.0568 | 0.0737 (101 m) | 0.0737 (101 m) | equal |
| Single 9 | 0.0956 | 0.0956 (0.89 m) | 0.0956 (0.89 m) | equal |
| Single 10 | 0.0495 | 0.0495 (0.95 m) | 0.0495 (0.95 m) | equal |

In brackets: largest position difference from the stored trajectory.

Other stages (not judged; their own `RESULT` line only checks a trend):

- **Fig. 3** (stage `sweep`), Berlin path 0 with speeds up to 1..20 m/s. The authors set no seed, so the values cannot match one by one. The single-scale error grows by 185 m per m/s (stored data: 181), the multiscale error by 9.8 (stored: 7.4). At 20 m/s the multiscale error is 328 m, the stored one 161 m.
- **Fig. 8** (stage `ga`), 24 genomes, 20 generations, seed 0, 3 processes instead of 14. 1D: best fitness -171 to -80 (stored: -156 to -94). 2D: -4819 to -1632 (stored: -1495 to -1480), improving last in generation 5. The 2D result is worse than the stored one; each run draws its own test speeds, so the values are not strictly comparable.
- **Vehicle simulator** (stage `simulator`): `TestEnvironmentPathPlanning.py`, unmodified, reproduces the seven stored test drives to 8e-13.

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/theresejoseph__Trajectory_Tracking_via_MCAN.git
cd theresejoseph__Trajectory_Tracking_via_MCAN
docker build -t mcan:demo .
docker run --rm mcan:demo                                          # Table I, about an hour
docker run --rm mcan:demo python docker/run_demo.py bundled        # Table I from the stored outputs, seconds
docker run --rm mcan:demo python docker/run_demo.py table1 Tokyo   # one row, a few minutes
docker run --rm mcan:demo python docker/run_demo.py sweep          # Fig. 3; also: simulator, ga
```

To use the corrected `fractional_shift`, run `git apply docker/fractional_shift.patch` before the build.

No GPU is used. The demo runs 3 worker processes; change this with `-e DEMO_JOBS=N`.

## Limitations / notes

- **What the errors measure.** The ground truth is the exact integration of the same speeds and angular velocities that the network receives. Table I is therefore the integration error of the network, with noise-free input. For Kitti the input comes from the ground-truth poses (checked: the stored speeds equal the pose differences), not from odometry.
- **City speeds.** The simulator drives at 0.25 to 0.31 m per step. The experiments replace these speeds with uniform random values between 0 and 20 for every step (`SelectiveMultiScalewithWraparound2D.py:88`) and keep only the angular velocities. The trajectories therefore do not follow the streets. The distances given in the paper (Tokyo 38, Brisbane 70, Berlin 167, New York 63 km) correspond to these redrawn speeds (38.1, 70.0, 167.2 and 63.7 km).
- **Metric.** The code adds the RMSE in x and the RMSE in y and does no alignment (`CAN.py:430-446`); the paper describes the RMSE after alignment.
- The tables use the first 4 of 5 Tokyo, 7 of 8 New York and 7 of 8 Brisbane paths.
- The network parameters in `CAN.py` are not the best genomes stored in `Results/GA_Results`, so the tuning that produced them cannot be checked. I used the released parameters.
- `SimpleGA_multiscale_dynamics.py` reads and writes `Results/GA_Experiment_Output`, but the folder in the repository is `Results/GA_Results`; the demo passes its own path.
- The patch was tested on the Kitti runs only. The city runs already match the stored files without it.
- Not run: map generation (`GeospatialRoadMaps.py`), path planning between random points, Figs. 6 and 7 as separate plots, and the scale ablation, which is not in the paper.
- Resources: 3 CPU cores, 3 worker processes, no compilation. The host was shared, so the times are only indicative.

## Reviewer note (2026-12-22)

- Recomputed from the 94 lines of the full run: 86 trajectories equal the stored ones, the 8 others are the Kitti runs listed above, and the ten means agree with Table I of the paper. The Kitti multiscale run 0 of the repeat is bit-identical.
- `success` is confirmed: the whole of Table I is simulated again with the authors' unmodified code, data and metric, against a criterion written beforehand, and the paper's main claim (the multiscale network is 3 to 19 times more accurate) holds on every dataset. Figs. 3 and 8 were also run; they follow the same trends but are not matched value by value, because the authors set no seed.
- The regression in `fractional_shift` was introduced after the paper (commit `0fbcac1`) and changes the Kitti means by at most 0.0006.
