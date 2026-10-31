# Public entry points

| File | Use |
|---|---|
| `setup_tracking.sh` | Create the Python/CUDA environment once |
| `tracking.py` | `setup-model`, `download`, and `run` (prepare → infer → eval) |
| `export_tracking.py` | Export only the published repository files |

Start with the [README](../README.md). Advanced implementations live in
`tracking_benchmark/`; a normal benchmark run does not require invoking them.
