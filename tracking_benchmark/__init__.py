"""Deformable material-point tracking benchmark harness."""


import os
from pathlib import Path


def repository_relative_path(path, root):
    """Keep artifact IDs relative to the repo across its four configured storage links.

    Resolve first to reject paths escaping both the checkout and configured artifact
    roots. Preserve a caller's logical repo path whenever it is still available.
    """
    root = Path(root).resolve()
    logical = Path(os.path.abspath(path))
    resolved = Path(path).resolve()
    locations = [(Path(), root)] + [
        (Path(name), (root / name).resolve())
        for name in ('data', 'checkpoints', 'results', 'annotations')
    ]
    for prefix, location in locations:
        try:
            relative = resolved.relative_to(location)
        except ValueError:
            continue
        try:
            logical_relative = logical.relative_to(root)
        except ValueError:
            return prefix / relative
        if logical.resolve() == resolved:
            return logical_relative
        return prefix / relative
    raise ValueError(f'{path} is outside the repository and configured artifact roots')
