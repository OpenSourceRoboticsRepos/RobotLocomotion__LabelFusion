# CLAUDE.md

## What this is

LabelFusion (ICRA 2018): makes per-pixel object labels and 6-DoF object poses for RGB-D recordings.
ElasticFusion reconstructs the scene, a person clicks three points per object and ICP aligns the object
mesh, then the meshes are rendered into every camera frame. Python 2 on top of Director (VTK 5, Qt 4).

## Layout

- `scripts/bin/`: the user commands. `run_prep` (ElasticFusion, PLY to VTP), `run_alignment_tool` (GUI),
  `run_create_data` (extract images, render labels), `run_resize`.
- `modules/labelfusion/registration.py`: table segmentation, cropping, ICP. `objectalignmenttool.py`: the
  three-click window. `rendertrainingimages.py`: labels and pose files. `utils.py`: paths.
- `scripts/smoothCameraPoses.py`: optional smoothing of the camera poses, used by the renderer if its output exists.
- `docker/`: the authors' 2017 image (`labelfusion.dockerfile`, CUDA 8) and the replication files below.

Data are expected in `<source>/data`: `object_data.yaml`, `object-meshes/`, `logs/<name>/`.

## Replication (headless)

```
docker build -f docker/Dockerfile.demo -t osrr/robotlocomotion__labelfusion:demo .
docker/fetch_sample.sh <data>     # 5.4 GB
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all -v <data>:/data:ro osrr/robotlocomotion__labelfusion:demo
```

- `Dockerfile.demo`: authors' image plus ElasticFusion rebuilt with CUDA 11.8, Xvfb and VirtualGL.
- `headless_env.sh`: environment and virtual display, to be sourced. `make_workdir.sh`: writable data folder in `/work`.
- `elasticfusion_gpu.sh`, `cuda_egl_shim.cpp`: OpenGL on the GPU without an X server, shared with CUDA.
- `simulated_clicks.py`: registration with simulated clicks through the authors' tool.
- `compare_labels.py`, `compare_trajectory.py`: comparison with the released results. `demo.sh`: all steps.

Labels are rendered with Mesa on the CPU. Do not render them through VirtualGL: `run_create_data` reads the back
buffer after the swap, which then holds the previous image.
