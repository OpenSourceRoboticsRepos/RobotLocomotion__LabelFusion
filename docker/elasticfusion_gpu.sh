#!/bin/bash
# ElasticFusion with an OpenGL context on the NVIDIA GPU, called by run_prep.
export LD_LIBRARY_PATH=/opt/glvnd/lib:$LD_LIBRARY_PATH
exec vglrun -d egl0 bash -c 'LD_PRELOAD=/opt/elasticfusion/libcuda_egl_shim.so:$LD_PRELOAD exec "$@"' \
  elasticfusion /opt/elasticfusion/GUI/build/ElasticFusion "$@"
