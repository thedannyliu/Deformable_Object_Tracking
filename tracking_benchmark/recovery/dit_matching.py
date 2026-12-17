"""Validate and read released DiTracker endpoints."""
from dataclasses import dataclass
import json
from pathlib import Path
import numpy as np
from tracking_benchmark.core.io import sha
from tracking_benchmark.core.query_timeline import common_query_start


@dataclass
class EndpointCandidate:
    xy: list
    visibility_score: float


class EndpointCache:
    def __init__(self, folder, clip, queries_path):
        self.manifest_path = Path(folder) / 'manifest.json'
        self.meta = json.loads(self.manifest_path.read_text())
        self.queries = json.loads(Path(queries_path).read_text())
        rgb = Path(clip) / 'rgb.npy'
        self.rgb = np.load(rgb, mmap_mode='r')
        total, self.height, self.width, _ = self.rgb.shape
        self.start = common_query_start(np.array([[q['frame_id']] for q in self.queries]), total)
        file = Path(folder) / 'endpoints.npz'
        if (self.meta['schema'] != 'dit-endpoints-v1' or self.meta['start'] != self.start
                or self.meta['rgb_sha256'] != sha(rgb) or self.meta['query_sha256'] != sha(queries_path)
                or self.meta['endpoints_sha256'] != sha(file) or self.meta['visibility_threshold'] != 0.5
                or self.meta['point_ids'] != [str(q['point_id']) for q in self.queries]):
            raise ValueError('Endpoint cache does not match frozen inputs')
        with np.load(file, allow_pickle=False) as arrays:
            self.tracks, self.scores = arrays['tracks'], arrays['scores']
        if self.scores.shape != (total-self.start, len(self.queries)) or self.tracks.shape != (*self.scores.shape, 2):
            raise ValueError('Endpoint prediction shape mismatch')

    def match(self, frame, point):
        if frame < self.start:
            return None
        score = self.scores[frame-self.start, point]
        xy = self.tracks[frame-self.start, point]
        if not (0.5 < score <= 1 and (xy >= 0).all() and (xy < [self.width, self.height]).all()):
            return None
        return EndpointCandidate(xy.tolist(), float(score))
