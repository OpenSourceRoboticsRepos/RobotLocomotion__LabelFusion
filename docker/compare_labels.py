#!/usr/bin/env python
"""Compare regenerated label images and pose files with a reference folder.

usage: compare_labels.py <reference images> <new images> <object_data.yaml> [out.json]

Prints, per object, the intersection over union (IoU) over the frames where the object is visible
in either image, the pixel agreement, and the pose differences. A trivial baseline is given too:
the reference label of the first frame used for every frame.
"""
from __future__ import division, print_function

import json
import os
import re
import sys

import numpy as np
import yaml
from PIL import Image

POSE = re.compile(r'^(\w+):\n  label: (\d+)\n  num_pixels: ([\d.]+)\n  pose: (\[.*\])$', re.M)


def read_png(path):
    return np.array(Image.open(path))


def read_poses(path):
    poses = {}
    with open(path) as stream:
        for name, _, _, pose in POSE.findall(stream.read()):
            position, quaternion = json.loads(pose)
            poses[name] = (np.array(position), np.array(quaternion))
    return poses


def iou(a, b, label):
    x, y = a == label, b == label
    union = np.logical_or(x, y).sum()
    if union == 0:
        return None
    return float(np.logical_and(x, y).sum() / union)


def summary(values):
    v = np.array(values)
    return dict(n=len(v), mean=float(v.mean()), median=float(np.median(v)),
                p05=float(np.percentile(v, 5)), min=float(v.min()))


def compare(ref_dir, new_dir, names):
    frames = sorted(f[:10] for f in os.listdir(new_dir) if re.match(r'^\d{10}_labels\.png$', f)
                    and os.path.exists(os.path.join(ref_dir, f)))
    first = read_png(os.path.join(ref_dir, frames[0] + '_labels.png'))
    ious = {n: [] for n in names}
    base = {n: [] for n in names}
    agree, rgb_equal, rgb_seen, shifts, turns, per_frame = [], 0, 0, [], [], []
    for frame in frames:
        a = read_png(os.path.join(ref_dir, frame + '_labels.png'))
        b = read_png(os.path.join(new_dir, frame + '_labels.png'))
        agree.append(float((a == b).mean()))
        current = []
        for name, label in names.items():
            value = iou(a, b, label)
            if value is not None:
                ious[name].append(value)
                current.append(value)
            value = iou(a, first, label)
            if value is not None:
                base[name].append(value)
        per_frame.append([int(frame), float(np.mean(current)) if current else None])
        rgb = [os.path.join(d, frame + '_rgb.png') for d in (ref_dir, new_dir)]
        if all(os.path.exists(p) for p in rgb):
            rgb_seen += 1
            rgb_equal += int(np.array_equal(read_png(rgb[0]), read_png(rgb[1])))
        files = [os.path.join(d, frame + '_poses.yaml') for d in (ref_dir, new_dir)]
        if all(os.path.exists(p) for p in files):
            p, q = [read_poses(f) for f in files]
            for name in set(p) & set(q):
                shifts.append(float(np.linalg.norm(p[name][0] - q[name][0]) * 1000))
                dot = min(1.0, abs(float(np.dot(p[name][1], q[name][1]))))
                turns.append(float(np.degrees(2 * np.arccos(dot))))
    every = [x for v in ious.values() for x in v]
    result = dict(
        frames=len(frames),
        ref_frames=len([f for f in os.listdir(ref_dir) if re.match(r'^\d{10}_labels\.png$', f)]),
        objects={n: summary(v) for n, v in ious.items() if v},
        all_objects=summary(every),
        baseline_first_frame=summary([x for v in base.values() for x in v]),
        pixel_agreement=float(np.mean(agree)), rgb_identical=[rgb_equal, rgb_seen],
        per_frame=per_frame)
    if shifts:
        result['pose_shift_mm'] = dict(median=float(np.median(shifts)),
                                       p95=float(np.percentile(shifts, 95)), max=max(shifts),
                                       share_ok=float(np.mean((np.array(shifts) <= 1)
                                                              & (np.array(turns) <= 0.1))))
        result['pose_turn_deg'] = dict(median=float(np.median(turns)),
                                       p95=float(np.percentile(turns, 95)), max=max(turns))
    return result


def main():
    with open(sys.argv[3]) as stream:
        names = {k: v['label'] for k, v in yaml.safe_load(stream).items()}
    result = compare(sys.argv[1], sys.argv[2], names)
    if len(sys.argv) > 4:
        with open(sys.argv[4], 'w') as stream:
            json.dump(result, stream)
    print('frames compared: %d of %d; RGB identical: %d of %d; pixels equal: %.3f %%' % (
        result['frames'], result['ref_frames'], result['rgb_identical'][0],
        result['rgb_identical'][1], 100 * result['pixel_agreement']))
    print('%-14s %6s %7s %7s %7s %7s' % ('IoU', 'n', 'mean', 'median', 'p05', 'min'))
    rows = sorted(result['objects'].items())
    rows += [('ALL', result['all_objects']), ('(first frame)', result['baseline_first_frame'])]
    for name, row in rows:
        print('%-14s %6d %7.4f %7.4f %7.4f %7.4f' % (
            name, row['n'], row['mean'], row['median'], row['p05'], row['min']))
    if 'pose_shift_mm' in result:
        print('object pose in camera frame: mm', result['pose_shift_mm'], 'deg',
              result['pose_turn_deg'])


if __name__ == '__main__':
    main()
