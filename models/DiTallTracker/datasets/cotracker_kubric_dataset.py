"""CoTracker3's Kubric videos (120 frames at 512x512, 32768 tracks each), in AllTracker's Kubric training pipeline.

Each video folder <name>/ holds frames/000.png..., <name>_trajs_2d.npy [N,S,2] (pixels) and <name>_visibility.npy [N,S].
Despite its name, the visibility file is True where a point is OCCLUDED (every out-of-frame point is True), as in
CoTracker's own loader, which negates it.
"""
import os

import imageio
import numpy as np

from datasets.kubric_movif_dataset import KubricMovifDataset

# Shared PACE ICE copy by default; set COTRACKER_KUBRIC_ROOT on other clusters (see the README's "Moving to another cluster").
DATA_ROOT = os.environ.get("COTRACKER_KUBRIC_ROOT",
                           "/storage/ice-shared/cs8803dml/Deformable-Tracking/data/CoTracker3_Kubric/train")
VAL_PCT = 10  # held out from every training subset


def split_videos(data_root, train_pct, seed=0):
    """(train, val) folders: a fixed shuffle of the videos, whose first train_pct% train and last VAL_PCT% validate.

    Every training subset contains the smaller ones, and none of them overlaps the validation videos.
    """
    assert 0 < train_pct <= 100 - VAL_PCT, f"train_pct must be in (0, {100 - VAL_PCT}]"
    names = sorted(n for n in os.listdir(data_root) if os.path.isdir(os.path.join(data_root, n)))
    folders = [os.path.join(data_root, names[i]) for i in np.random.default_rng(seed).permutation(len(names))]
    n_val = round(len(folders) * VAL_PCT / 100)
    return folders[:round(len(folders) * train_pct / 100)], folders[-n_val:]


class CoTrackerKubricDataset(KubricMovifDataset):
    def __init__(self, data_root, videos, **kwargs):
        self.videos = list(videos)
        super().__init__(data_root=data_root, **kwargs)

    def find_videos(self, data_root, seq_len):
        return list(self.videos)

    def load_video(self, index):
        fol = self.seq_names[index]
        name = os.path.basename(fol)
        trajs = np.load(os.path.join(fol, f"{name}_trajs_2d.npy"), mmap_mode="r")  # N,S,2
        occluded = np.load(os.path.join(fol, f"{name}_visibility.npy"), mmap_mode="r")  # N,S
        frame_paths = sorted(os.listdir(os.path.join(fol, "frames")))
        S = len(frame_paths)
        assert trajs.shape[1] == S, (fol, trajs.shape, S)

        window = slice(0, S)
        if not (self.random_seq_len or self.random_frame_rate or self.random_first_frame) and S > self.seq_len:
            # read only the frames getitem_helper would slice out (it slices nothing when given seq_len frames)
            start = np.random.randint(0, S - self.seq_len + 1)
            window = slice(start, start + self.seq_len)
        rgbs = np.stack([imageio.v2.imread(os.path.join(fol, "frames", p))[..., :3] for p in frame_paths[window]])
        trajs = np.ascontiguousarray(trajs[:, window].transpose(1, 0, 2))
        visibs = np.ascontiguousarray(~occluded[:, window].T)
        return rgbs, trajs, visibs, np.ones_like(visibs), name


def kubric_val_dataset(data_root=DATA_ROOT, crop_size=(384, 512), seq_len=24):
    """The held-out videos, centre-cropped without augmentation; seed numpy and torch per index for fixed clips."""
    _, val = split_videos(data_root, 100 - VAL_PCT)
    return CoTrackerKubricDataset(data_root, val, crop_size=crop_size, seq_len=seq_len, traj_per_sample=256,
                                  use_augs=False, shuffle=False, only_first=True)
