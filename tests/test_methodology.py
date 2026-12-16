import copy
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("methodology", ROOT / "scripts/validate_methodology.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
contracts = json.loads((ROOT / "methodology-contracts.json").read_text())

class MethodologyTests(unittest.TestCase):
    def test_examples(self):
        for skill, fields in contracts.items():
            with self.subTest(skill=skill):
                doc = json.loads((ROOT / skill / "references/example.json").read_text())
                self.assertEqual(mod.validate(doc, skill, fields), [])
                key = fields[0]
                for mutation in (
                    {"status":"VERIFICATO"},
                    {"status":"MANCANTE","value":"invented"},
                    {"status":"CONFLITTO_FONTI","sources":[]},
                    {"status":[]},
                    {"value":"N/D"},
                ):
                    bad = copy.deepcopy(doc)
                    bad["rows"][0]["data"][key].update(mutation)
                    self.assertTrue(mod.validate(bad, skill, fields), mutation)
                bad = copy.deepcopy(doc)
                bad["outcome"] = "COMPLETO"
                self.assertTrue(mod.validate(bad, skill, fields))
                bad = copy.deepcopy(doc)
                bad["rows"].append(copy.deepcopy(bad["rows"][0]))
                self.assertTrue(mod.validate(bad, skill, fields))
