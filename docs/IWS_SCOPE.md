# IWS is outside this tracking release

IWS / Interactive World Simulator and the world-memory experiments are a separate
research direction. This release covers deformable material-point tracking,
dataset preparation, benchmark inference and independent evaluation.

The research workspace may still contain `scripts/world_memory/`,
`configs/world_memory/`, `tests/world_memory/`, `.venv-iws/` and
`external/interactive_world_sim/`. These are excluded from the team release and
are not dependencies of `scripts/tracking.py`. Tracking setup does not install,
train, evaluate or launch IWS.

The advanced released point-tracker helpers named `tracking_benchmark/adapters/memory_tracking_utils.py` and
`tracking_benchmark/adapters/run_memory_tracker.py` are tracking adapters and are independent of IWS.
World-memory results should not be presented as deformable tracking benchmark
results. A future IWS release should use its own repository or independently
reviewed package and setup documentation.
