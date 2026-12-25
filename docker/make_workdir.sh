#!/bin/bash
# Usage: make_workdir.sh <log name> [raw]
# Creates /work with the layout that LabelFusion expects (its "data" folder), linking the
# read-only inputs of one sample log from /data. Results produced by the authors that must be
# regenerated (images, labels) are left out. With "raw", only the recording itself is linked.
set -eu
src=/data/LabelFusion_Sample_Data
work=${WORK_DIR:-/work}
log=$1
dst=$work/logs/$log
mkdir -p "$dst"
ln -sfn "$src/object-meshes" "$work/object-meshes"
ln -sfn "$src/object_data.yaml" "$work/object_data.yaml"
files="original_log.lcmlog info.yaml"
if [ "${2:-}" != raw ]; then
  files="$files posegraph.posegraph reconstructed_pointcloud.vtp registration_result.yaml"
  files="$files transforms.yaml above_table_pointcloud.vtp"
fi
for f in $files; do
  if [ -e "$src/logs/$log/$f" ]; then ln -sfn "$src/logs/$log/$f" "$dst/$f"; fi
done
echo "$dst"
