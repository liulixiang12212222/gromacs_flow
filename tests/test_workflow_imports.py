import importlib
import unittest

class WorkflowImportTests(unittest.TestCase):
    def test_workflow_modules_import_without_top_level_tools_alias(self):
        ligand = importlib.import_module('protein_ligand.main')
        protein = importlib.import_module('protein_protein.main')
        self.assertTrue(hasattr(ligand, 'MDSimulation'))
        self.assertTrue(hasattr(protein, 'MDSimulation'))

if __name__ == '__main__': unittest.main()
