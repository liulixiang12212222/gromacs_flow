import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class PackageLayoutTests(unittest.TestCase):
    def test_workflow_and_tool_directories_are_importable_packages(self):
        for directory in ('protein_ligand', 'protein_ligand/tools', 'protein_protein', 'protein_protein/tools'):
            with self.subTest(directory=directory):
                self.assertTrue((ROOT / directory / '__init__.py').is_file())

if __name__ == '__main__': unittest.main()
