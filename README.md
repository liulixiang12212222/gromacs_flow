# GROMACS MD workflows

A Python/Conda project containing two configurable GROMACS workflow implementations:

- `protein-ligand`: split a protein–ligand complex, parameterize the ligand, combine topologies, then simulate.
- `protein-protein`: prepare a protein complex and run the same broad simulation stages with protein-complex-specific topology and analysis handling.

The shared package supplies path resolution, list-argument command execution, serializable plans, configuration loading, MDP generation, and executable workflow adapters. The CLI dry-run and normal execution use the same plan; workflow actions call the packaged workflow implementations, and migrated tool helpers accept the shared command runner. `sobtop/` and existing simulation results are not part of the refactor.

## Requirements

Linux is the initial target because GROMACS, MPI, AmberTools and ACPYPE combinations are platform-dependent. `environment-cpu.yml` requests the Conda-forge GROMACS package without pinning a CUDA variant; `environment.yml` is an alias specification for the same dependencies, not a tested GPU lock. GPU availability depends on the solver-selected GROMACS build and compatible host NVIDIA driver. Verify `gmx` or `gmx_mpi`, `pdb2gmx`, `acpype`, `antechamber`, and `obabel` are available in the activated environment before a production run. The Conda solver was not verifiable in this restricted workspace, so resolve the environment on the target machine before use.

## Install with Conda (no Pixi)

```bash
conda env create -f environment-cpu.yml
conda activate mdflow-cpu
python -m pip install -e .
```

`environment-cpu.yml` is a portable dependency specification, not a lockfile. `environment.yml` currently contains the same package set for compatibility. For reproducibility on a specific cluster, test and export a platform-specific lock after confirming its GROMACS/MPI/CUDA build.

## Run

Use a copy of the appropriate config and change all paths and scientific parameters deliberately. Relative input paths are resolved from the configuration directory; output paths are resolved from the configured workflow directory:

```bash
mdflow protein-ligand -c protein_ligand/config.yaml
mdflow protein-protein -c protein_protein/config.yaml
```

Preview the executable workflow plan without executing GROMACS or creating output files. Python actions are represented in the JSON plan without serializing their callable bodies:

```bash
mdflow protein-ligand -c protein_ligand/config.yaml --dry-run --json
```

Direct invocation remains supported from each workflow directory:

```bash
cd protein_ligand && python main.py -c config.yaml
cd protein_protein && python main.py -c config.yaml
```

The top-level configs use placeholder relative input paths and are not ready-to-run examples. Replace them with your own structures and review force field, topology options, GPU settings, and simulation parameters before running. Private batch configurations, runtime logs, parameter notes, and the `sobtop/` simulation data are intentionally excluded from this repository.

## Repository layout

```text
mdflow/                 shared paths, commands, plans, configuration, MDP, and CLI
protein_ligand/         protein–ligand workflow and legacy tools
protein_protein/        protein-complex workflow and legacy tools
tests/                  lightweight unit tests
```

## Validation

```bash
python -m pytest
python -m compileall -q mdflow protein_ligand protein_protein
mdflow --help
```

On the audited target host, `pytest` was not installed in the available Conda/Python environments, so compile checks and self-contained behavior checks were used instead. Install the project test dependencies and run the pytest suite before production use. Unit tests do not validate force-field correctness or run a full molecular dynamics calculation. Before research production use, validate both workflows on a small known system and inspect generated topologies, MDPs, GROMACS warnings, and trajectory outputs.

## GitHub publication checklist

- Review rights for any structures or force-field assets before adding them.
- Keep private configs, large run data, and structures out of Git; use external storage or Git LFS only when appropriate.
- Test environment solving on the target host, then run the validation commands above.
