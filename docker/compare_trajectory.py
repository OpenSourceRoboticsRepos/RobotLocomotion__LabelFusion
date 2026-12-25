#!/usr/bin/env python
"""Compare two ElasticFusion pose files (time x y z qx qy qz qw), without any alignment.

usage: compare_trajectory.py <reference.posegraph> <new.posegraph> [more...]
"""
from __future__ import division, print_function

import sys

import numpy as np


def compare(reference, other):
    a, b = np.loadtxt(reference), np.loadtxt(other)
    common = np.intersect1d(np.round(a[:, 0] * 1e6), np.round(b[:, 0] * 1e6))
    a = a[np.in1d(np.round(a[:, 0] * 1e6), common)]
    b = b[np.in1d(np.round(b[:, 0] * 1e6), common)]
    shift = np.linalg.norm(a[:, 1:4] - b[:, 1:4], axis=1) * 1000
    dots = np.abs(np.sum(a[:, 4:] * b[:, 4:], axis=1))
    dots /= np.linalg.norm(a[:, 4:], axis=1) * np.linalg.norm(b[:, 4:], axis=1)
    turn = np.degrees(2 * np.arccos(np.clip(dots, -1, 1)))
    still = np.linalg.norm(a[:, 1:4] - a[0, 1:4], axis=1) * 1000
    return dict(frames=len(common), rmse_mm=float(np.sqrt(np.mean(shift ** 2))),
                max_mm=float(shift.max()), mean_turn_deg=float(turn.mean()),
                max_turn_deg=float(turn.max()), still_rmse_mm=float(np.sqrt(np.mean(still ** 2))))


if __name__ == '__main__':
    for path in sys.argv[2:]:
        r = compare(sys.argv[1], path)
        print('%s: %d frames, position RMSE %.2f mm (max %.2f), rotation mean %.3f deg (max %.3f); '
              'camera that never moves %.1f mm' % (
                  path, r['frames'], r['rmse_mm'], r['max_mm'], r['mean_turn_deg'],
                  r['max_turn_deg'], r['still_rmse_mm']))
