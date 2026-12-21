"""Workflow-specific plan adapters."""
from .protein_ligand import build_plan as protein_ligand_plan
from .protein_protein import build_plan as protein_protein_plan

__all__ = ["protein_ligand_plan", "protein_protein_plan"]
