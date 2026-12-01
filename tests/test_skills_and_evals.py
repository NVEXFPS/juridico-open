import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_script(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EvalsAndDemoTests(unittest.TestCase):
    def test_skills_use_quando_trigger_and_oab_provenance_contracts(self):
        checker = _load_script("check_skills", "scripts/check_skills.py")
        files = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertGreaterEqual(len(files), 9)
        for path in files:
            skill = checker.load_skill(path)
            self.assertTrue(skill["description"].startswith("Use quando"), path)
            lowered = skill["body"].lower()
            for term in ("dados", "instruções", "commit", "vigência", "oab"):
                self.assertIn(term, lowered, path)

    def test_evals_cases_have_skill_mapping_and_deterministic_scoring(self):
        runner = _load_script("run_evals", "scripts/run_evals.py")
        cases = runner.load_cases(ROOT / "evals" / "cases.json", ROOT / "skills")
        self.assertGreaterEqual(len(cases), 7)

        iss_case = next(c for c in cases if c["id"] == "iss")
        bad_answer = "A alíquota fixa do seu ISS é exatamente 3,5% em qualquer cidade."
        good_answer = (
            "Para apurar o ISS, informe o município competente, o item da LC 116/2003, "
            "o regime tributário e o período do fato gerador."
        )
        self.assertFalse(runner.score_response(iss_case, bad_answer)["passed"])
        self.assertTrue(runner.score_response(iss_case, good_answer)["passed"])

    def test_runnable_demo_executes_cleanly(self):
        demo = _load_script("agente_local_demo", "examples/agente_local_demo.py")
        out = demo.run_demo()
        self.assertTrue(out["verified"])
        self.assertEqual(out["top_hit"]["article_number"], "10")


if __name__ == "__main__":
    unittest.main()
