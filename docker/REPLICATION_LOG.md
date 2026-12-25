---
venue: ICRA
year: 2018
repo: RobotLocomotion__LabelFusion
url: https://github.com/RobotLocomotion/LabelFusion
commit: e4d90be
paper: "Label Fusion: A Pipeline for Generating Ground Truth Labels for Real RGBD Data of Cluttered Scenes"
languages: Python 2, C++, CUDA
ros: none
upstream_docker: "prebuilt image (2017) still runs Director, but its ElasticFusion (CUDA 8) aborts on the first frame on an RTX 30 GPU"
replication_files: CLAUDE.md, docker/ (Dockerfile.demo, demo.sh, fetch_sample.sh, headless_env.sh, make_workdir.sh, simulated_clicks.py, compare_labels.py, compare_trajectory.py, elasticfusion_gpu.sh, cuda_egl_shim.cpp)
base_image: robotlocomotion/labelfusion (sha256:4367d13e, Ubuntu 16.04)
gpu_required: "optional"
data: "downloaded (authors' sample: object meshes and two labelled logs, 5.4 GB)"
demo: "drill log: ElasticFusion on the raw recording, table segmentation, simulated clicks with ICP, label rendering, comparison with the released labels"
run_command: "docker build -f docker/Dockerfile.demo -t osrr/robotlocomotion__labelfusion:demo . && docker/fetch_sample.sh <data> && docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all -v <data>:/data:ro osrr/robotlocomotion__labelfusion:demo"
result: partial
result_detail: "Labelling pipeline works on both sample logs: released labels re-rendered with IoU 0.9999 or more once the authors' camera poses are matched; full run from the raw recording 0.977 and 0.888; 3 simulated clicks plus ICP recover the released pose in 153 of 160 trials. Failed: camera path of one log (15.8 mm, limit 10) and pose files. Not tested: human clicks, segmentation networks (547 GB data set)"
fixes: "ElasticFusion rebuilt with CUDA 11.8 (__shfl_down to __shfl_down_sync); Xvfb and VirtualGL for headless OpenGL; small library so that CUDA finds the EGL context; dead apt sources removed; ply converter fetched at build time"
image_size: 3.5 GB
build_minutes: 5
work_minutes: 125
date: "2026-12-26"
---

## Summary

LabelFusion turns an RGB-D recording into per-pixel object labels. ElasticFusion reconstructs the scene,
a person clicks three points per object, ICP aligns the object mesh, and the meshes are rendered into every
frame. The authors' sample has two 35-second logs: one with a drill, one with seven objects.

- **The pipeline still works**, from the raw recording to the labels, with ElasticFusion rebuilt for a current GPU.
- **The released labels can be reproduced almost pixel for pixel**, but the two logs were made differently: one
  with raw camera poses, the other with poses smoothed by a script that the README does not mention.
- **That script damages the last frames.** In the seven-object log the released labels drift off the objects over the
  last four or five frames; the last frame is clearly wrong.
- **ICP does what the paper says**: it turns rough clicks into a good pose. The clicks here were simulated.

The result is `partial`: nobody clicked, two of the seven checks failed, and the network experiments
(Figs. 5 to 9) need the full 547 GB data set, above the download limit. No network was trained.

## Repository

- `scripts/bin/`: `run_prep` (ElasticFusion), `run_alignment_tool` (GUI), `run_create_data` (images and labels).
- Python 2 on Director (VTK 5, Qt 4). The authors' Docker image has everything compiled.
- The networks were trained with another repository (DrSleep/tensorflow-deeplab-resnet); no weights are released.
- The sample holds raw logs, camera poses, reconstructions, object poses, images, labels and pose files.

## Steps

1. **Criterion** written on 2026-12-25 at 23:02, before any comparison: checks C1 to C7 below. The file listing,
   one pose file and one label picture had been seen. No threshold was changed later. One addendum covers a
   rerun after a memory failure (step 5).
2. **Image.** The authors' image starts, but its ElasticFusion stops on the first frame of an RTX 3080:
   `Error: invalid texture reference`. The same sources were rebuilt with CUDA 11.8. One change was needed:
   `__shfl_down` is now `__shfl_down_sync`.
3. **No display.** VirtualGL gives ElasticFusion an OpenGL context on the GPU, but CUDA could not share textures with
   it (`unknown error`): CUDA found VirtualGL's emulated GLX context instead of the real EGL one. A 20-line
   preloaded library (`cuda_egl_shim.cpp`) fixes this.
4. **Rendering on the CPU.** Labels rendered through VirtualGL were wrong: `run_create_data` reads the back buffer after
   the swap (`rendertrainingimages.py:100`), which then held the previous image. Mesa keeps the buffer, so
   labels were rendered with Mesa.
5. **Runs.** ElasticFusion three times per log, four rendering runs, 480 click trials, two full runs from the raw
   log. The seven-object click run was killed at the 20 GB memory limit, because the alignment tool keeps meshes in
   memory. It was repeated with one process per object; the part already done gave identical numbers.
6. **Demo** on the final image: PASS with the GPU (2 min), and PASS without it, using the released reconstruction.

Hardware: RTX 3080 Laptop, 3 CPU cores. ElasticFusion used about 5 minutes of GPU time in total.

## Result

IoU is the mean over all objects and frames. "Released" means the authors' files in the sample. Agreement with them
shows that the result can be reproduced, not that the labels are accurate; only C6 looks at accuracy.

| Check | Limit | Drill log | Seven-object log | Verdict |
|---|---|---|---|---|
| C1 Labels from released poses, documented command | IoU 0.95 | 1.0000 | 0.954 | pass |
| C1b Same, camera poses smoothed first | IoU 0.95 | 0.968 | 0.9999 | pass |
| C2 Pose files within 1 mm and 0.1 deg, documented command | 95 % | 100 % | 24 % | **fail** |
| C2 Same, smoothed | 95 % | 37 % | 100 % | **fail** |
| C3 Simulated clicks (10 mm noise) plus ICP | 80 % good | 20 of 20 | 133 of 140 | pass |
| C4 ElasticFusion camera path, RMSE | 10 mm | 7.8 | 15.8 | **fail** |
| C5 Whole pipeline from the raw log | IoU 0.80 | 0.977 | 0.888 | pass |
| C6 Released drill label against polygons, 3 frames each | IoU 0.80 | 0.880 | 0.869 | pass |

Trivial baseline for C1 and C5 (label of the first frame used for all): 0.191 and 0.067.

### Rendering (C1, C2)

All 2,044 extracted colour images are identical to the released ones. Each log is matched by one setting only:
the drill log by the raw poses, the seven-object log by `scripts/smoothCameraPoses.py`. With that setting the poses
are identical and at least 99.999 % of the pixels agree. The smoothed pose file is not in the sample.

### Clicks and ICP (C3)

Three points were drawn on the mesh and matched to the reconstruction near the **released** pose, plus Gaussian noise.
They were passed to the callbacks that a mouse click triggers. A trial is good if the mesh surface is within 3 mm on
average and the centre within 10 mm of the released pose. 20 trials for each of 8 objects.

| Noise per axis | Good, clicks only | Good, with ICP |
|---|---|---|
| 5 mm | 71 of 160 | 158 of 160 |
| 10 mm (main case) | 22 of 160 | 153 of 160 |
| 20 mm | 1 of 160 | 101 of 160 |

- At 10 mm the median surface distance falls for all 8 objects, for example from 4.5 to 0.9 mm for the drill in the
  first log. The oil bottle is the weakest (14 of 20).
- ICP is not safe with very rough clicks: at 20 mm more than a third of the trials end in a wrong pose.
- ICP cannot fix the rotation of the soup can about its axis (median 11.6 degrees). It does not change the label.

This shows that ICP recovers a known answer from rough clicks. It says nothing about how well or how fast a person
clicks. The paper's 30 seconds per object was not tested.

### ElasticFusion (C4)

| | RMSE, no alignment (runs 1, 2, 3) | Camera that never moves | RMSE after rigid alignment (post hoc) |
|---|---|---|---|
| Drill | 7.8, 7.8, 7.8 mm | 615 mm | 1.2 mm |
| Seven objects | 15.8, 15.8, 15.8 mm | 946 mm | 2.1 mm |

The seven-object log fails the limit. The difference builds up in about the first ten frames and then stays nearly
constant, so the new path has almost the same shape but is shifted. The two libraries (CUDA 8 and 11.8) and GPUs differ; which
of them causes the shift was not checked.

### Whole pipeline (C5)

Own reconstruction, own table segmentation (repeating the authors' table click), one simulated alignment per
object, own labels. In the seven-object log the objects score 0.89 to 0.94, except the oil bottle with
0.715, whose ICP ended 13 degrees off. The clicks were placed from the released poses, which are about 16 mm off in the new
reconstruction, so they were rougher than intended.

### Accuracy (C6)

The paper compares two drill labels with a person's polygons: 84.4 % and 81.4 %. The sample has no manual labels.
**The AI agent that ran this replication** drew the drill's outline in six colour images, chosen beforehand, before
opening their labels. IoU with the released labels: 0.875, 0.880, 0.884 (drill log); 0.805, 0.891, 0.910 (seven
objects). Mean 0.874, all above 80 %. This agrees with the paper's "above 80 %", with other images and
another annotator, who is not a person.

### Time (C7)

| Step, relative to the log duration | Paper, Fig. 3 (read off the chart) | Here |
|---|---|---|
| ElasticFusion (with file conversion) | about 1 | 0.6 to 0.7 |
| Images and labels | about 5 | 8.9 (one object), 23 (seven objects) |

Rendering ran in software on 3 CPU cores, so its time cannot be compared with the paper's.

### Problems found in the code and the released data

- **Smoothing breaks both ends of the camera path.** `np.convolve(..., mode='same')` (`smoothCameraPoses.py:81`) pads
  with zeros, so the first and last five poses are pulled towards the origin. In the seven-object log the last camera
  position is 167 mm off, and the released labels of the last frame clearly miss the objects, while
  labels from the unsmoothed poses fit. Users of the data set may want to drop the last five frames of such logs. How many
  logs were smoothed is unknown.
- **Angles are unwrapped along the wrong axis** (`smoothCameraPoses.py:121`): `np.unwrap` works across roll, pitch and yaw instead of over
  time. It matters only when an angle passes 180 degrees.
- **Some labels use a neighbouring frame's camera pose.** The renderer looks poses up by the image's own timestamp
  (`rendertrainingimages.py:150`), while ElasticFusion stores the timestamp of the whole message, about 2 ms apart in the frame checked. 178 of
  1,041 and 91 of 1,003 frames get the pose of a frame one or two steps away. In the drill log this moves the object by up to 7 mm.
- **Crop distance.** The paper keeps scene points within 1 cm of the roughly aligned mesh; the code uses 2 cm
  (`registration.py:329`).

### Demo output

```
[demo] trajectory against the released one: posegraph.posegraph: 1041 frames, position RMSE 7.77 mm (max 14.85), rotation mean 0.397 deg (max 0.648); camera that never moves 615.3 mm
[clicks] drill        sigma 10.0 mm: surface distance clicks 3.24, ICP 1.38 mm; failed 0 of 1
[demo] camera RMSE 7.8 mm (limit 10), mean label IoU 0.964 over 299 frames (limit 0.80)
[demo] RESULT: PASS
```

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/RobotLocomotion__LabelFusion.git
cd RobotLocomotion__LabelFusion
docker build -f docker/Dockerfile.demo -t osrr/robotlocomotion__labelfusion:demo .
docker/fetch_sample.sh <data>
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all -v <data>:/data:ro osrr/robotlocomotion__labelfusion:demo
```

`-e DEMO_LOG=2017-06-15-73` selects the seven-object log, and `-e DEMO_SECONDS=40` labels a whole log. That
combination was not run through the demo script. Without `--gpus all` the demo skips ElasticFusion. To re-render the released labels:

```
docker run --rm -v <data>:/data:ro osrr/robotlocomotion__labelfusion:demo bash -c '
  . docker/headless_env.sh; cd $(docker/make_workdir.sh 2017-06-15-73)
  directorPython $LABELFUSION_SOURCE_DIR/scripts/smoothCameraPoses.py   # leave out for the drill log
  run_create_data > log.txt 2>&1; R=/data/LabelFusion_Sample_Data
  python $LABELFUSION_SOURCE_DIR/docker/compare_labels.py $R/logs/2017-06-15-73/images images $R/object_data.yaml'
```

## Limitations / notes

- Only 2 of the 138 scenes were used. The seven-object log is one scene, so C3 and C5 say little about other clutter.
- Not run: the segmentation networks, the global registration methods that the paper rejected, and data collection.
- C6 rests on six images and one non-human annotator.
- ElasticFusion's licence allows non-commercial use only.
