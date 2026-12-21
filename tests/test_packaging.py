import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class PackagingTests(unittest.TestCase):
    def test_installed_cli_includes_both_legacy_workflow_packages(self):
        text = (ROOT / 'pyproject.toml').read_text()
        match = re.search(r'(?ms)^\[tool\.setuptools\.packages\.find\]\s*\n(.*?)(?=^\[|\Z)', text)
        self.assertIsNotNone(match, 'setuptools package discovery must be configured')
        include = re.search(r'(?m)^include\s*=\s*\[(.*?)\]', match.group(1))
        self.assertIsNotNone(include, 'package discovery must declare include patterns')
        patterns = re.findall(r'"([^"]+)"', include.group(1))
        self.assertIn('protein_ligand*', patterns)
        self.assertIn('protein_protein*', patterns)

    def test_runtime_dependencies_cover_packaged_workflow_imports(self):
        text = (ROOT / 'pyproject.toml').read_text()
        dependency_match = re.search(r'(?ms)^dependencies\s*=\s*\[(.*?)\]', text)
        self.assertIsNotNone(dependency_match)
        dependencies = dependency_match.group(1).lower()
        self.assertIn('pyyaml', dependencies)
        self.assertIn('biopython', dependencies)

if __name__ == '__main__':
    unittest.main()
