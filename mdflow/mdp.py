"""Shared GROMACS MDP writer."""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

BASE_TEMPLATE = {
    "title": ("Simulation", "; Simulation title"),
    "integrator": ("steep", "; Use steep for energy minimization, md for dynamics"),
    "emtol": (1000.0, "; Energy minimization convergence threshold (kJ/mol/nm)"),
    "emstep": (0.01, "; Energy minimization step size"),
    "nsteps": (50000, "; Number of steps"),
    "dt": (0.002, "; Dynamics integration time step (2 fs)"),
    "define": ("", "; Preprocessor definitions"),
    "continuation": ("no", "; Set to no for first run, yes for restart"),
    "nstxout": (0, "; Coordinate output frequency"),
    "nstvout": (0, "; Velocity output frequency"),
    "nstfout": (0, "; Force output frequency"),
    "nstenergy": (500, "; Energy output frequency"),
    "nstlog": (500, "; Log update frequency"),
    "nstxout-compressed": (5000, "; Compressed coordinate output frequency"),
    "compressed-x-grps": ("System", "; Groups saved in compressed coordinates"),
    "constraint-algorithm": ("lincs", "; LINCS constraint algorithm"),
    "constraints": ("h-bonds", "; Constrain bonds involving hydrogen"),
    "lincs-iter": (1, "; LINCS iteration accuracy"),
    "lincs-order": (4, "; LINCS order"),
    "cutoff-scheme": ("Verlet", "; Neighbor searching scheme"),
    "ns-type": ("grid", "; Neighbor search method"),
    "nstlist": (10, "; Neighbor list update frequency"),
    "rcoulomb": (1.0, "; Electrostatic cutoff (nm)"),
    "rvdw": (1.0, "; Van der Waals cutoff (nm)"),
    "coulombtype": ("PME", "; Electrostatics"),
    "DispCorr": ("EnerPres", "; Dispersion correction"),
    "pme-order": (4, "; PME interpolation order"),
    "fourierspacing": (0.16, "; FFT grid spacing for PME"),
    "tcoupl": ("V-rescale", "; Thermostat"),
    "tc-grps": ("Protein Non-Protein", "; Temperature coupling groups"),
    "tau-t": ("0.1 0.1", "; Temperature coupling time constants"),
    "ref-t": ("300 300", "; Reference temperatures"),
    "pcoupl": ("no", "; Barostat"),
    "pcoupltype": ("isotropic", "; Pressure coupling type"),
    "tau-p": (2.0, "; Pressure coupling time constant"),
    "ref-p": (1.0, "; Reference pressure"),
    "compressibility": (4.5e-5, "; Compressibility"),
    "refcoord-scaling": ("com", "; Reference coordinate scaling"),
    "pbc": ("xyz", "; Periodic boundary conditions"),
    "gen-vel": ("no", "; Generate velocities"),
    "gen-temp": (300, "; Initial temperature"),
    "gen-seed": (-1, "; Random seed"),
}

CATEGORIES = {
    "General Information": ["title", "define"],
    "Core Run Parameters": ["integrator", "emtol", "emstep", "nsteps", "dt", "continuation"],
    "Output Control": ["nstxout", "nstvout", "nstfout", "nstenergy", "nstlog", "nstxout-compressed", "compressed-x-grps"],
    "Constraint Parameters": ["constraint-algorithm", "constraints", "lincs-iter", "lincs-order"],
    "Non-bonded Interactions": ["cutoff-scheme", "ns-type", "nstlist", "rcoulomb", "rvdw", "coulombtype", "DispCorr", "pme-order", "fourierspacing"],
    "Ensemble Control - Temperature": ["tcoupl", "tc-grps", "tau-t", "ref-t"],
    "Ensemble Control - Pressure": ["pcoupl", "pcoupltype", "tau-p", "ref-p", "compressibility", "refcoord-scaling"],
    "Periodic Boundary Conditions": ["pbc"],
    "Velocity Generation": ["gen-vel", "gen-temp", "gen-seed"],
}


def generate_stage_mdp(stage_name: str, stage_params: dict, output_dir: str | Path = ".", *, base_template: dict | None = None) -> Path:
    """Write stage parameters over readable defaults and return the created path."""
    if not stage_name or Path(stage_name).name != stage_name:
        raise ValueError("stage_name must be a non-empty filename component")
    if not isinstance(stage_params, dict):
        raise TypeError("stage_params must be a dictionary")
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    params: dict[str, tuple[object, str]] = dict(BASE_TEMPLATE if base_template is None else base_template)
    for key, value in stage_params.items():
        if isinstance(value, tuple) and len(value) == 2:
            params[key] = (value[0], str(value[1]))
        else:
            old_comment = params.get(key, (None, ""))[1]
            params[key] = (value, old_comment)
    lines: list[str] = []
    written: set[str] = set()
    for category, keys in CATEGORIES.items():
        present = [key for key in keys if key in params]
        if not present:
            continue
        lines.append(f"; {category}")
        for key in present:
            value, comment = params[key]
            lines.append(f"{key:<30} = {value}" + (f"  {comment}" if comment else ""))
            written.add(key)
        lines.append("")
    rest = sorted(set(params) - written)
    if rest:
        lines.append("; Other Parameters")
        for key in rest:
            value, comment = params[key]
            lines.append(f"{key:<30} = {value}" + (f"  {comment}" if comment else ""))
    out_path = out_dir / f"{stage_name}.mdp"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("生成 MDP 文件: %s", out_path)
    return out_path
