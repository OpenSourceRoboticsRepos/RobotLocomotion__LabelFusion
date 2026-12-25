#!/bin/bash
# Source this inside the container: sets the LabelFusion environment and starts a virtual display.
export LABELFUSION_SOURCE_DIR=/opt/labelfusion
export DIRECTOR_INSTALL_DIR=/root/install
export LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-}
export PYTHONPATH=${PYTHONPATH:-}
source "$LABELFUSION_SOURCE_DIR/setup_environment.sh"
export ELASTIC_FUSION_EXECUTABLE=$LABELFUSION_SOURCE_DIR/docker/elasticfusion_gpu.sh

if [ -z "${DISPLAY:-}" ]; then
  export DISPLAY=:77
  Xvfb "$DISPLAY" -screen 0 1600x1200x24 +extension GLX >/dev/null 2>&1 &
  XVFB_PID=$!
  for _ in $(seq 50); do [ -e /tmp/.X11-unix/X77 ] && break; sleep 0.2; done
fi

# Runs a command with OpenGL on the NVIDIA GPU instead of Mesa's software renderer.
on_gpu() {
  LD_LIBRARY_PATH=/opt/glvnd/lib:$LD_LIBRARY_PATH vglrun -d egl0 "$@"
}

stop_display() {
  if [ -n "${XVFB_PID:-}" ]; then kill "$XVFB_PID" 2>/dev/null; wait "$XVFB_PID" 2>/dev/null; fi
}
