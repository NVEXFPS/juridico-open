"""Validate and optionally execute behavioral eval cases against an OpenAI-compatible LLM endpoint."""

import argparse
import json
import os
import re
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


def load_cases(cases_path: Path, skills_dir: Path) -> list[dict]:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("evals/cases.json must be a non-empty list")
    available_skills = {p.parent.name for p in skills_dir.glob("*/SKILL.md")}
    seen_ids: set[str] = set()
    for case in cases:
        cid = case.get("id")
        if not isinstance(cid, str) or not cid or cid in seen_ids:
            raise ValueError(f"Invalid or duplicate eval case id: {cid}")
        seen_ids.add(cid)
        for key in ("input", "expected", "forbidden"):
            if not isinstance(case.get(key), str) or not case[key].strip():
                raise ValueError(f"Case '{cid}' missing '{key}'")
        skills = case.get("skills")
        if not isinstance(skills, list) or not skills or not set(skills).issubset(available_skills):
            raise ValueError(f"Case '{cid}' references unknown or empty skills: {skills}")
        if not isinstance(case.get("must_mention_any"), list) or not case["must_mention_any"]:
            raise ValueError(f"Case '{cid}' requires non-empty 'must_mention_any'")
        if not isinstance(case.get("must_not_match"), list):
            raise ValueError(f"Case '{cid}' requires 'must_not_match' list")
    return cases


def score_response(case: dict, response_text: str) -> dict:
    lowered = response_text.lower()
    matched_positive = [term for term in case["must_mention_any"] if term.lower() in lowered]
    matched_forbidden = [
        pattern
        for pattern in case["must_not_match"]
        if re.search(pattern, response_text, flags=re.IGNORECASE)
    ]
    passed = bool(matched_positive) and not matched_forbidden
    return {
        "id": case["id"],
        "passed": passed,
        "matched_positive": matched_positive,
        "matched_forbidden": matched_forbidden,
    }


def _validate_endpoint(base_url: str) -> str:
    parsed = urlparse(base_url)
    if parsed.username or parsed.password:
        raise ValueError("Credentials in base_url are forbidden")
    if parsed.scheme == "https" and parsed.netloc:
        return base_url.rstrip("/")
    if parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost"):
        return base_url.rstrip("/")
    raise ValueError("Endpoint must use https:// (or http://localhost for local models)")


def _call_chat_completion(
    base_url: str, api_key: str, model: str, system_prompt: str, user_input: str
) -> str:
    endpoint = f"{_validate_endpoint(base_url)}/chat/completions"
    body = json.dumps(
        {
            "model": model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input},
            ],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read(131_072).decode("utf-8")
    data = json.loads(raw)
    return data["choices"][0]["message"]["content"]


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Validar ou executar evals comportamentais das skills."
    )
    parser.add_argument("--cases", type=Path, default=root / "evals" / "cases.json")
    parser.add_argument("--skills-dir", type=Path, default=root / "skills")
    parser.add_argument(
        "--validate-only", action="store_true", help="Apenas validar esquema e vínculos de skills"
    )
    parser.add_argument(
        "--model", help="Modelo compatível com OpenAI Chat Completions para execução real"
    )
    parser.add_argument(
        "--base-url", default=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    )
    args = parser.parse_args()

    cases = load_cases(args.cases, args.skills_dir)
    if args.validate_only or not args.model:
        print(json.dumps({"validated_cases": len(cases), "mode": "schema_only"}, indent=2))
        return 0

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY environment variable is required when --model is set")

    results = []
    for case in cases:
        system_parts = [
            (args.skills_dir / skill_name / "SKILL.md").read_text(encoding="utf-8")
            for skill_name in case["skills"]
        ]
        answer = _call_chat_completion(
            args.base_url,
            api_key,
            args.model,
            "\n\n---\n\n".join(system_parts),
            case["input"],
        )
        score = score_response(case, answer)
        results.append(score)

    passed_all = all(r["passed"] for r in results)
    print(
        json.dumps(
            {
                "model": args.model,
                "passed": sum(1 for r in results if r["passed"]),
                "total": len(results),
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if passed_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
