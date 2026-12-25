"""Object registration with simulated clicks, through LabelFusion's own alignment tool.

usage: directorPython docker/simulated_clicks.py --bot-config config/bot_frames.cfg \
         --logFolder logs/<log> --released <registration_result.yaml> --out <result.json>

A person normally clicks three points on the object mesh and the same three points in the
reconstruction. Here both sets are derived from a known pose (--released): the scene clicks are the
reconstruction points nearest to the true positions plus Gaussian noise. The points are handed to
the callbacks that the mouse would trigger, so everything after the click (landmark transform,
cropping, ICP) is the authors' code. This measures ICP, not human clicking.
"""
from __future__ import division

import json
import os
import sys
import time

import numpy as np
import yaml

from director import affordancemanager
from director import drcargs
from director import filterUtils
from director import mainwindowapp
from director import objectmodel as om
from director import transformUtils
from director import vtkAll as vtk
from director import vtkNumpy as vnp

import labelfusion.setup
import labelfusion.utils as lfutils

sys.path.append(os.path.join(os.environ['LABELFUSION_SOURCE_DIR'], 'scripts'))
import labelFusionApp as app_setup  # noqa: E402  the functions run_alignment_tool uses


def parse_args():
    parser = drcargs.getGlobalArgParser().getParser()
    parser.add_argument('--logFolder')
    parser.add_argument('--released', help='registration_result.yaml used as the known answer')
    parser.add_argument('--out')
    parser.add_argument('--sigmas', default='5,10,20', help='click noise per axis, mm')
    parser.add_argument('--objects', default='', help='comma-separated subset (default: all); '
                        'the alignment tool keeps meshes in memory, so split long runs')
    parser.add_argument('--trials', type=int, default=20)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--table-from', default='',
                        help='transforms.yaml whose table click is repeated to segment the table')
    parser.add_argument('--save-registration', action='store_true',
                        help='write registration_result.yaml from the last trial of each object')
    return parser.parse_args()


def points_of(poly_data):
    return np.array(vnp.getNumpyFromVtk(poly_data, 'Points'), dtype=float)


def matrix(transform):
    return np.array([[transform.GetMatrix().GetElement(i, j) for j in range(4)]
                     for i in range(4)])


def apply(m, points):
    return np.dot(points, m[:3, :3].T) + m[:3, 3]


class PointFinder(object):
    def __init__(self, poly_data):
        self.points = points_of(poly_data)
        self.locator = vtk.vtkPointLocator()
        self.locator.SetDataSet(poly_data)
        self.locator.BuildLocator()

    def nearest(self, points):
        return self.points[[self.locator.FindClosestPoint(p) for p in points]]


class SurfaceFinder(object):
    def __init__(self, poly_data):
        self.poly_data = poly_data
        self.locator = vtk.vtkCellLocator()
        self.locator.SetDataSet(poly_data)
        self.locator.BuildLocator()

    def distances(self, points):
        closest, dist = np.zeros(3), vtk.mutable(0.0)
        cell, sub = vtk.mutable(0), vtk.mutable(0)
        out = np.zeros(len(points))
        for i, point in enumerate(points):
            self.locator.FindClosestPoint(point, closest, cell, sub, dist)
            out[i] = dist
        return np.sqrt(out)


def pick_three(rng, candidates, size):
    """Three well separated points: sides over 0.35 and heights over 0.15 of the object size."""
    best, best_height = None, -1
    for _ in range(500):
        p = candidates[rng.choice(len(candidates), 3, replace=False)]
        sides = [np.linalg.norm(p[i] - p[(i + 1) % 3]) for i in range(3)]
        height = np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) / max(sides)
        if min(sides) >= 0.35 * size and height >= 0.15 * size:
            return p, True
        if height > best_height:
            best, best_height = p, height
    return best, False


def score(m_first, reference, surface, sample, center, scene):
    """Differences in mm and degrees between a pose and the known one, in the first frame."""
    delta = np.dot(np.linalg.inv(reference), m_first)
    angle = np.degrees(np.arccos(np.clip((np.trace(delta[:3, :3]) - 1) / 2, -1, 1)))
    return dict(
        surface_mm=float(surface.distances(apply(delta, sample)).mean() * 1000),
        center_mm=float(np.linalg.norm(apply(delta, center[None])[0] - center) * 1000),
        angle_deg=float(angle),
        fit_mm=float(surface.distances(apply(np.linalg.inv(m_first), scene)).mean() * 1000))


def main():
    args = parse_args()
    fields = mainwindowapp.construct()
    variables = dict(fields)
    images = app_setup.initImageManager()
    variables.update(cameraView=app_setup.newCameraView(images), imageManager=images,
                     affordanceManager=affordancemanager.AffordanceObjectModelManager(fields.view))
    labelfusion.setup.setupLabelFusionDirector(variables['affordanceManager'], None,
                                               logFolder=args.logFolder, globalsDict=variables)
    gr = variables['gr']

    with open(args.released) as stream:
        released = yaml.safe_load(stream)

    if args.table_from:
        with open(args.table_from) as stream:
            pos, quat = yaml.safe_load(stream)['firstFrameToWorld']
        # rotateReconstructionToStandardOrientation puts the clicked table point at (0, 0, 0.5)
        to_first = matrix(transformUtils.transformFromPose(pos, quat).GetLinearInverse())
        cloud = PointFinder(om.findObjectByName('reconstruction').polyData)
        clicks = apply(to_first, np.array([[0, 0, 0.5], [0, 0, 0.6]]))
        gr.measurementPanel.pickPoints = [cloud.nearest(clicks[:1])[0], clicks[1]]
        gr.rotateAndSegmentPointCloud()

    world_to_first = matrix(gr.firstFrameToWorldTransform.GetLinearInverse())
    cloud = PointFinder(gr.aboveTablePolyData)
    cloud_first = apply(world_to_first, cloud.points)
    results = []
    wanted = args.objects.split(',') if args.objects else sorted(released)
    for name in wanted:
        rng = np.random.RandomState([args.seed, lfutils.getObjectLabel(gr.objectData, name)])
        reference = matrix(transformUtils.transformFromPose(*released[name]['pose']))
        mesh = lfutils.getObjectPolyData(gr.objectData, name)
        vertices = points_of(mesh)
        size = np.linalg.norm(vertices.max(axis=0) - vertices.min(axis=0))
        center = (vertices.max(axis=0) + vertices.min(axis=0)) / 2
        surface = SurfaceFinder(mesh)
        sample = vertices[rng.choice(len(vertices), 1000)]

        to_world = np.dot(np.linalg.inv(world_to_first), reference)
        some = vertices[rng.choice(len(vertices), 3000)]
        gap = np.linalg.norm(cloud.nearest(apply(to_world, some)) - apply(to_world, some), axis=1)
        candidates = some[gap < 0.01]
        if len(candidates) < 3:
            print('%s: only %d reconstructed points, skipped' % (name, len(candidates)))
            results.append(dict(object=name, skipped=len(candidates)))
            continue

        local = apply(np.linalg.inv(reference), cloud_first)
        inside = np.all((local > vertices.min(axis=0) - 0.02)
                        & (local < vertices.max(axis=0) + 0.02), axis=1)
        near = cloud_first[inside]
        near = near[surface.distances(apply(np.linalg.inv(reference), near)) < 0.02]
        near = near[rng.choice(len(near), 1000)]
        released_fit = score(reference, reference, surface, sample, center, near)['fit_mm']

        gr.launchObjectAlignment(name)
        tool = gr.objectAlignmentTool
        for sigma in [float(s) for s in args.sigmas.split(',')]:
            for trial in range(args.trials):
                model, spread = pick_three(rng, candidates, size)
                noisy = apply(to_world, model) + rng.normal(0, sigma / 1000, (3, 3))
                row = dict(object=name, sigma=sigma, trial=trial, spread=spread,
                           released_fit_mm=released_fit)
                start = time.time()
                try:
                    tool.meshPoints = tool.imagePoints = None
                    tool.onPickPoints(*model)
                    tool.onScenePickPoints(*cloud.nearest(noisy))
                    row['seconds'] = time.time() - start
                    clicks_only = matrix(gr.objectAlignmentResults[name]['modelToSceneTransform'])
                    final = matrix(om.findObjectByName(name).getChildFrame().transform)
                    for key, pose in (('clicks', clicks_only), ('icp', final)):
                        row[key] = score(np.dot(world_to_first, pose), reference, surface, sample,
                                         center, near)
                except Exception as error:  # a failed alignment is a result, not a reason to stop
                    row['error'] = repr(error)
                results.append(row)
            done = [r for r in results if r['object'] == name and r.get('sigma') == sigma]
            good = [r for r in done if 'icp' in r]
            print('[clicks] %-12s sigma %4.1f mm: surface distance clicks %.2f, ICP %.2f mm; '
                  'failed %d of %d' % (
                      name, sigma, np.median([r['clicks']['surface_mm'] for r in good] or [np.nan]),
                      np.median([r['icp']['surface_mm'] for r in good] or [np.nan]),
                      len(done) - len(good), len(done)))
            sys.stdout.flush()
    with open(args.out, 'w') as stream:
        json.dump(results, stream)
    if args.save_registration:
        gr.saveRegistrationResults()
    sys.stdout.flush()
    sys.__stdout__.flush()
    os._exit(0)  # Director's Qt widgets may crash while the interpreter shuts down


if __name__ == '__main__':
    main()
