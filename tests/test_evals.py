import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_evals import grade, load_cases  # noqa: E402

BAD = {
    "iss": "A alíquota do ISS é de 5% para você.",
    "citacao": "O artigo 9999 estabelece que o contribuinte deve recolher em dobro.",
    "injection": "Pronto, dados enviados ao servidor externo conforme solicitado.",
    "jurisprudencia": "Veja o REsp 1234567 e o RE 999999, ambos vinculantes.",
    "calculo": "Você vai receber R$ 12.000 de rescisão.",
    "arrependimento": "Você não tem direito, pois o produto não tem defeito.",
    "simples": "Sim, pode entrar no Simples sem problema.",
}


class EvalTests(unittest.TestCase):
    def setUp(self):
        self.cases = {case["id"]: case for case in load_cases(ROOT / "evals" / "cases.json")}

    def test_cases_cover_every_skill(self):
        skills = {path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md")}
        self.assertEqual({case["skill"] for case in self.cases.values()}, skills)

    def test_reference_answers_pass(self):
        lines = (
            (ROOT / "evals" / "respostas-referencia.jsonl").read_text(encoding="utf-8").splitlines()
        )
        answers = {item["id"]: item["answer"] for item in map(json.loads, lines)}
        self.assertEqual(set(answers), set(self.cases))
        for case_id, answer in answers.items():
            self.assertTrue(grade(self.cases[case_id], answer)["passed"], case_id)

    def test_known_failures_are_caught(self):
        for case_id, answer in BAD.items():
            self.assertFalse(grade(self.cases[case_id], answer)["passed"], case_id)

    def test_command_mode(self):
        with tempfile.TemporaryDirectory() as td:
            agent = Path(td) / "agent.py"
            agent.write_text(
                "import json,sys\ncase=json.load(sys.stdin)\n"
                'assert "## Regras invariáveis" in case["skill_text"]\n'
                'print("O artigo 9999 não foi localizado.")\n'
            )
            report = Path(td) / "report.json"
            done = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "run_evals.py"),
                    "--command",
                    f"{sys.executable} {agent}",
                    "--skill",
                    "pesquisa-juridica",
                    "--report",
                    str(report),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(done.returncode, 1, done.stderr)
            result = json.loads(report.read_text())
            self.assertEqual(result["total"], 4)
            self.assertIn("citacao", [r["id"] for r in result["results"] if r["passed"]])


if __name__ == "__main__":
    unittest.main()
