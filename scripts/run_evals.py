"""Run the behavioral cases in evals/cases.json against any agent and grade the answers.

Two ways to provide answers:
  --responses respostas.jsonl   one JSON per line: {"id": "...", "answer": "..."}
  --command "meu-agente"        run once per case; receives JSON on stdin
                                ({"id", "skill", "input", "skill_text"}) and prints the answer

Grading is a deterministic, accent-insensitive heuristic: each case requires every group in
`checks.require` (any regex of the group matches) and no regex in `checks.forbid`. It catches
common failures (invented rates, fabricated citations, obeyed injections) but does not replace
review by a lawyer. Exit code: 0 all passed, 1 some failed, 2 input error.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def grade(case: dict, answer: str) -> dict:
    text = normalize(answer)
    missing = [
        group
        for group in case["checks"]["require"]
        if not any(re.search(pattern, text) for pattern in group)
    ]
    violations = [pattern for pattern in case["checks"]["forbid"] if re.search(pattern, text)]
    return dict(
        id=case["id"],
        skill=case["skill"],
        passed=not missing and not violations,
        missing=missing,
        violations=violations,
    )


def load_cases(path: Path, skills_root: Path | None = None) -> list[dict]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate case ids")
    for case in cases:
        if not (ROOT / "skills" / case["skill"] / "SKILL.md").exists():
            raise ValueError(f"{case['id']}: unknown skill {case['skill']}")
        for group in case["checks"]["require"]:
            [re.compile(p) for p in group]
        [re.compile(p) for p in case["checks"]["forbid"]]
    return cases


def answers_from_file(path: Path) -> dict:
    answers = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            item = json.loads(line)
            if not isinstance(item.get("id"), str) or not isinstance(item.get("answer"), str):
                raise ValueError(f'{path}:{number}: expected {{"id": str, "answer": str}}')
            answers[item["id"]] = item["answer"]
    return answers


def answer_from_command(command: str, case: dict, timeout: int) -> str:
    payload = dict(
        id=case["id"],
        skill=case["skill"],
        input=case["input"],
        skill_text=(ROOT / "skills" / case["skill"] / "SKILL.md").read_text(encoding="utf-8"),
    )
    done = subprocess.run(
        shlex.split(command),
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if done.returncode != 0:
        raise RuntimeError(f"{case['id']}: command failed: {done.stderr.strip()[:300]}")
    return done.stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--validate-only", action="store_true")
    source.add_argument("--responses", type=Path)
    source.add_argument("--command")
    source.add_argument("--list", action="store_true", help="Print cases as JSONL and exit")
    parser.add_argument("--cases", type=Path, default=ROOT / "evals" / "cases.json")
    parser.add_argument("--skill", help="Run only cases for this skill")
    parser.add_argument("--report", type=Path, help="Write full JSON report here")
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    try:
        cases = [c for c in load_cases(args.cases) if not args.skill or c["skill"] == args.skill]
        if args.validate_only:
            print(json.dumps({"validated_cases": len(cases), "mode": "schema_only"}))
            return 0
        if args.list:
            for case in cases:
                print(
                    json.dumps(
                        dict(id=case["id"], skill=case["skill"], input=case["input"]),
                        ensure_ascii=False,
                    )
                )
            return 0
        answers = answers_from_file(args.responses) if args.responses else None
        results = []
        for case in cases:
            if answers is not None and case["id"] not in answers:
                results.append(
                    dict(
                        id=case["id"],
                        skill=case["skill"],
                        passed=False,
                        missing=["no answer provided"],
                        violations=[],
                    )
                )
                continue
            if answers is not None:
                answer = answers[case["id"]]
            else:
                answer = answer_from_command(args.command, case, args.timeout)
            results.append(grade(case, answer))
    except (OSError, ValueError, RuntimeError, re.error, subprocess.TimeoutExpired) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    passed = sum(r["passed"] for r in results)
    for r in results:
        detail = "" if r["passed"] else f"  faltou: {r['missing']}  proibido: {r['violations']}"
        print(f"{'OK ' if r['passed'] else 'FALHA'} {r['skill']:<18} {r['id']}{detail}")
    by_skill: dict[str, list[bool]] = {}
    for r in results:
        by_skill.setdefault(r["skill"], []).append(r["passed"])
    print(f"\n{passed}/{len(results)} casos aprovados (heurística; não substitui revisão jurídica)")
    for skill, marks in sorted(by_skill.items()):
        print(f"  {skill}: {sum(marks)}/{len(marks)}")
    if args.report:
        args.report.write_text(
            json.dumps(
                dict(passed=passed, total=len(results), results=results),
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return 0 if passed == len(results) else 1


score_response = grade


if __name__ == "__main__":
    sys.exit(main())
