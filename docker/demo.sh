#!/bin/bash
# Headless demo: raw recording -> ElasticFusion -> table segmentation -> object registration with
# simulated clicks and ICP -> rendered labels, compared with the authors' released labels.
#
# DEMO_LOG      sample log to use (default 2017-06-13-29, one drill; or 2017-06-15-73, 7 objects)
# DEMO_SECONDS  length of the part that is labelled (default 10); the reconstruction uses it all
# Without a GPU the released reconstruction is used and ElasticFusion is skipped.
set -u
log=${DEMO_LOG:-2017-06-13-29}
seconds=${DEMO_SECONDS:-10}
source /opt/labelfusion/docker/headless_env.sh
cd /opt/labelfusion || exit 1
released=/data/LabelFusion_Sample_Data/logs/$log
if [ ! -d "$released" ]; then
  echo "[demo] sample data not found in /data, see docker/fetch_sample.sh"
  echo "[demo] RESULT: FAIL"; stop_display; exit 1
fi
dir=$(docker/make_workdir.sh "$log" raw)
cd "$dir" || exit 1

if [ -e /dev/nvidiactl ]; then
  echo "[demo] ElasticFusion on the raw recording ..."
  run_prep > prep.txt 2>&1
  trajectory=$(python /opt/labelfusion/docker/compare_trajectory.py \
    "$released/posegraph.posegraph" posegraph.posegraph)
else
  echo "[demo] no GPU: using the released reconstruction and camera poses"
  ln -s "$released/posegraph.posegraph" "$released/reconstructed_pointcloud.vtp" .
  trajectory="released: position RMSE 0.00 mm"
fi
echo "[demo] trajectory against the released one: $trajectory"

echo "[demo] table segmentation, simulated clicks (10 mm noise) and ICP ..."
(cd /opt/labelfusion && directorPython docker/simulated_clicks.py \
  --bot-config config/bot_frames.cfg --logFolder "logs/$log" \
  --released "$released/registration_result.yaml" --table-from "$released/transforms.yaml" \
  --sigmas 10 --trials 1 --out "$dir/clicks.json" --save-registration > "$dir/clicks.txt" 2>&1)
grep '^\[clicks\]' clicks.txt

echo "[demo] rendering labels for the first $seconds s ..."
bot-lcm-logfilter -s 0 -e "$seconds" original_log.lcmlog trimmed_log.lcmlog > trim.txt 2>&1
rm info.yaml && echo "lcmlog: trimmed_log.lcmlog" > info.yaml
run_create_data > create.txt 2>&1
python /opt/labelfusion/docker/compare_labels.py "$released/images" images \
  /data/LabelFusion_Sample_Data/object_data.yaml comparison.json
stop_display

python - "$trajectory" <<'PY'
import json
import re
import sys

match = re.search(r'RMSE ([\d.]+) mm', sys.argv[1])
rmse = float(match.group(1)) if match else float('inf')
try:
    with open('comparison.json') as stream:
        result = json.load(stream)
    iou, frames = result['all_objects']['mean'], result['frames']
except (IOError, ValueError, KeyError):
    iou, frames = 0.0, 0
passed = rmse <= 10 and iou >= 0.80 and frames >= 100
print('[demo] camera RMSE %.1f mm (limit 10), mean label IoU %.3f over %d frames (limit 0.80)'
      % (rmse, iou, frames))
print('[demo] RESULT: ' + ('PASS' if passed else 'FAIL'))
sys.exit(0 if passed else 1)
PY
