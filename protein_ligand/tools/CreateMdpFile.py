"""Backward-compatible wrapper retaining protein-ligand MDP defaults."""
try:
    from mdflow.mdp import BASE_TEMPLATE as _BASE_TEMPLATE, generate_stage_mdp as _generate
except ModuleNotFoundError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from mdflow.mdp import BASE_TEMPLATE as _BASE_TEMPLATE, generate_stage_mdp as _generate

BASE_TEMPLATE = dict(_BASE_TEMPLATE)
BASE_TEMPLATE.update({
    "define": ("    ", "; Position restrain protein"),
    "nstxout-compressed": (5000, "; Compressed coordinate output frequency (production only)"),
    "nstlist": (1, "; Neighbor list update frequency"),
    "coulombtype": ("cutoff", "; Use cutoff for ions stage, PME for others"),
    "fourierspacing": (0.16, "; FFT grid spacing for PME"),
    "tc-grps": ("Protein Non-Protein", "; Temperature coupling in two groups for accuracy"),
    "tau-t": ("0.1 0.1", "; Temperature coupling time constant (ps)"),
    "ref-t": ("300 300", "; Reference temperature (K)"),
    "pcoupltype": ("isotropic", "; Isotropic pressure coupling"),
    "refcoord-scaling": ("com", "; Center of mass scaling"),
})


def generate_stage_mdp(stage_name: str, stage_params: dict, output_dir: str = "."):
    return _generate(stage_name, stage_params, output_dir, base_template=BASE_TEMPLATE)


__all__ = ["BASE_TEMPLATE", "generate_stage_mdp"]
