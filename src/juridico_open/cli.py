import argparse
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import sysconfig
from pathlib import Path
from urllib.parse import urlparse

from . import __version__
from .core import (
    build_index,
    get_article,
    index_info,
    read_excerpt,
    read_from_index,
    search,
    verify_reference,
    verify_references,
)

PROGRESS_EVERY = 200
DEFAULT_UPSTREAM_URL = "https://github.com/NVEXFPS/leis.git"
SPARSE_PRESETS: dict[str, tuple[str, ...]] = {
    "amostra": (
        "/constituicao.md",
        "/LICENSE",
        "/COBERTURA.md",
    ),
    "essencial": (
        "/constituicao.md",
        "/federal/decretos-lei/1940/del-2848-1940-12-07.md",
        "/federal/decretos-lei/1942/del-4657-1942-09-04.md",
        "/federal/decretos-lei/1943/del-5452-1943-05-01.md",
        "/federal/leis-ordinarias/1966/lei-5172-1966-10-25.md",
        "/federal/leis-ordinarias/1976/lei-6404-1976-12-15.md",
        "/federal/leis-ordinarias/1990/lei-8078-1990-09-11.md",
        "/federal/leis-ordinarias/1991/lei-8212-1991-07-24.md",
        "/federal/leis-ordinarias/1991/lei-8213-1991-07-24.md",
        "/federal/leis-ordinarias/1999/lei-9784-1999-01-29.md",
        "/federal/leis-ordinarias/2002/lei-10406-2002-01-10.md",
        "/federal/leis-ordinarias/2015/lei-13105-2015-03-16.md",
        "/federal/leis-ordinarias/2018/lei-13709-2018-08-14.md",
        "/federal/leis-ordinarias/2021/lei-14133-2021-04-01.md",
        "/federal/leis-complementares/2025/lcp-214-2025-01-16.md",
        "/jurisprudencia/stf/",
        "/jurisprudencia/stj/",
        "/jurisprudencia/tst/",
        "/LICENSE",
        "/COBERTURA.md",
    ),
    "federal": (
        "/constituicao.md",
        "/federal/",
        "/reguladores/",
        "/tratados/",
        "/jurisprudencia/",
        "/LICENSE",
        "/COBERTURA.md",
    ),
    "jurisprudencia": (
        "/constituicao.md",
        "/jurisprudencia/",
        "/LICENSE",
        "/COBERTURA.md",
    ),
}


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], text=True, stderr=subprocess.DEVNULL
    ).strip()


def revision(root: Path) -> str:
    top = git(root, "rev-parse", "--show-toplevel")
    if Path(top).resolve() != root.resolve():
        raise ValueError("Corpus must be a Git checkout root")
    if git(root, "status", "--porcelain"):
        raise ValueError("Corpus checkout is dirty")
    return git(root, "rev-parse", "HEAD")


def git_entries(root: Path, paths: list[str] | None = None):
    """Stream (path, blob) from the Git index; skip-worktree entries do not exist locally."""
    cmd = ["git", "-C", str(root), "ls-files", "-s", "-t", "-z"]
    if paths is not None:
        safe_paths = [
            p for p in paths if isinstance(p, str) and p and not p.startswith("-") and "\\" not in p
        ]
        if not safe_paths:
            return
        cmd.extend(["--", *safe_paths])
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    assert proc.stdout is not None
    buffer = b""
    try:
        while True:
            chunk = proc.stdout.read(1 << 16)
            if not chunk:
                break
            buffer += chunk
            while b"\0" in buffer:
                entry, buffer = buffer.split(b"\0", 1)
                if not entry:
                    continue
                header, _, path = entry.partition(b"\t")
                tag, mode, blob, stage = header.split()
                if tag == b"S" or stage != b"0" or mode == b"160000":
                    continue
                yield path.decode("utf-8"), blob.decode("ascii")
    finally:
        try:
            proc.stdout.close()
        except OSError:
            pass
        code = proc.wait()
        if code not in (0, -13):
            raise subprocess.CalledProcessError(code, proc.args)


def _manifest_for(root: Path, paths) -> dict:
    wanted = sorted({p for p in paths if isinstance(p, str) and p})
    if not wanted:
        return {}
    return dict(git_entries(root, wanted))


def _progress(done: int, path: str | None = None) -> None:
    if done % PROGRESS_EVERY == 0:
        print(f"\r{done} documentos indexados", end="", file=sys.stderr, flush=True)


def _load_references(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("Referências devem ser um objeto, uma lista ou JSONL")
    return data


def _skills_root(checkout_root: Path | None = None) -> Path:
    """Prefer the development tree; otherwise use the installed data directory."""
    checkout = (checkout_root or Path(__file__).resolve().parents[2]) / "skills"
    if checkout.is_dir():
        return checkout
    installed = Path(sysconfig.get_path("data")) / "share" / "juridico-open" / "skills"
    if installed.is_dir():
        return installed
    raise ValueError("Skills não encontradas nesta instalação")


def _list_skills(root: Path) -> list[dict]:
    import yaml

    skills = []
    for path in sorted(root.glob("*/SKILL.md")):
        parts = path.read_text(encoding="utf-8").split("---", 2)
        metadata = yaml.safe_load(parts[1]) if len(parts) == 3 else {}
        skills.append(
            {
                "name": (metadata or {}).get("name", path.parent.name),
                "description": (metadata or {}).get("description"),
                "path": str(path.parent),
            }
        )
    return skills


def _validate_upstream_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "file"):
        raise ValueError("Upstream URL must use https:// or file://")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in upstream URL are forbidden")
    if parsed.scheme == "https" and not parsed.netloc:
        raise ValueError("Upstream HTTPS URL requires a host")
    return url


def _resolve_pinned_commit(corpus: Path, explicit_commit: str | None) -> str:
    if explicit_commit is not None:
        if not re.fullmatch(r"[0-9a-f]{40}", explicit_commit):
            raise ValueError("Commit must be a 40-character lowercase hex SHA")
        return explicit_commit
    gitlink = subprocess.check_output(
        ["git", "rev-parse", f"HEAD:{corpus.as_posix()}"],
        text=True,
    ).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", gitlink):
        raise ValueError("Could not resolve 40-char gitlink SHA for corpus")
    return gitlink


def fetch_corpus(
    corpus: Path,
    preset: str = "essencial",
    *,
    uf: str | None = None,
    commit: str | None = None,
    upstream_url: str = DEFAULT_UPSTREAM_URL,
    index_output: Path | None = None,
) -> dict:
    if preset not in SPARSE_PRESETS:
        raise ValueError(f"Unknown preset: {preset}")
    patterns = list(SPARSE_PRESETS[preset])
    if uf is not None:
        uf_clean = uf.strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", uf_clean):
            raise ValueError("UF must be a two-letter state code (e.g. SP)")
        patterns.extend([f"/estaduais/{uf_clean}/", f"/municipais/{uf_clean}/"])

    validated_url = _validate_upstream_url(upstream_url)
    target_sha = _resolve_pinned_commit(corpus, commit)
    use_blob_filter = validated_url.startswith("https://")

    if not (corpus / ".git").exists():
        corpus.parent.mkdir(parents=True, exist_ok=True)
        clone_cmd = ["git", "clone", "--quiet", "--no-checkout"]
        if use_blob_filter:
            clone_cmd.append("--filter=blob:none")
        clone_cmd.extend(["--", validated_url, str(corpus)])
        subprocess.run(clone_cmd, check=True)
    else:
        fetch_cmd = ["git", "-C", str(corpus), "fetch", "--quiet"]
        if use_blob_filter:
            fetch_cmd.append("--filter=blob:none")
        fetch_cmd.extend(["origin", target_sha])
        subprocess.run(fetch_cmd, check=True)

    subprocess.run(
        ["git", "-C", str(corpus), "sparse-checkout", "set", "--no-cone", "--", *patterns],
        check=True,
    )
    subprocess.run(["git", "-C", str(corpus), "checkout", "--quiet", target_sha], check=True)

    result: dict = {
        "corpus": str(corpus),
        "preset": preset,
        "uf": uf.strip().upper() if uf else None,
        "commit": revision(corpus),
    }
    if index_output is not None:
        stats = build_index(
            corpus,
            index_output,
            result["commit"],
            entries=git_entries(corpus),
        )
        result["index"] = str(index_output)
        result["documents"] = stats["documents"]
        result["articles"] = stats["articles"]
    return result


def _parse_lines_arg(value: str | None) -> tuple[int | None, int | None]:
    if value is None:
        return None, None
    match = re.fullmatch(r"(\d+):(\d+)", value.strip())
    if not match:
        raise ValueError("--lines must follow START:END format (e.g. 1:80)")
    return int(match.group(1)), int(match.group(2))


def _add_index_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--corpus", type=Path, default=Path("data/leis"))
    parser.add_argument("--output", type=Path, default=Path(".cache/index.sqlite"))
    parser.add_argument(
        "--allow-audit",
        action="store_true",
        help="inclui candidatos/, snapshots/, backup/ e auditorias/",
    )
    parser.add_argument("--max-file-bytes", type=int, default=None)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--include", action="append")


def _add_search_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--index", type=Path, default=Path(".cache/index.sqlite"))
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--tipo")
    parser.add_argument("--uf")
    parser.add_argument("--ano")
    parser.add_argument("--versao", help="filtra versao_texto, ex.: original ou compilada")
    parser.add_argument(
        "--excluir-revogadas",
        action="store_true",
        help="exclui apenas normas marcadas como revogadas na fonte",
    )
    parser.add_argument("--jsonl", action="store_true")
    parser.add_argument("--mode", choices=("all", "any", "phrase"), default="all")
    parser.add_argument("--path", dest="path_prefix")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Busca jurídica com proveniência; não certifica vigência."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    index_parser = sub.add_parser("index", help="constrói o índice local")
    _add_index_arguments(index_parser)

    search_parser = sub.add_parser("search", help="busca dispositivos com proveniência")
    _add_search_arguments(search_parser)

    article_parser = sub.add_parser("article", help="consulta um artigo pelo número")
    article_parser.add_argument("--index", type=Path, default=Path(".cache/index.sqlite"))
    article_parser.add_argument("--path", required=True)
    article_parser.add_argument("--number", required=True)

    read_parser = sub.add_parser("read", help="lê artigo ou linhas diretamente do corpus Git")
    read_parser.add_argument("--corpus", type=Path, default=Path("data/leis"))
    read_parser.add_argument("--path", required=True)
    read_parser.add_argument("--article")
    read_parser.add_argument("--index", type=Path)
    read_parser.add_argument("--occurrence", type=int)
    read_parser.add_argument("--lines")

    info_parser = sub.add_parser("info", help="mostra metadados do índice")
    info_parser.add_argument("--index", type=Path, default=Path(".cache/index.sqlite"))

    verify_parser = sub.add_parser("verify", help="verifica integridade de referências")
    verify_parser.add_argument("--corpus", type=Path, default=Path("data/leis"))
    group = verify_parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--reference", type=Path)
    group.add_argument("--references", type=Path)

    fetch_parser = sub.add_parser("fetch", help="materializa recorte sparse na revisão fixada")
    fetch_parser.add_argument("--preset", choices=sorted(SPARSE_PRESETS), default="essencial")
    fetch_parser.add_argument("--uf")
    fetch_parser.add_argument("--corpus", type=Path, default=Path("data/leis"))
    fetch_parser.add_argument("--index", type=Path, default=Path(".cache/index.sqlite"))
    fetch_parser.add_argument("--no-index", action="store_true")
    fetch_parser.add_argument("--commit")
    fetch_parser.add_argument("--upstream-url", default=DEFAULT_UPSTREAM_URL)

    mcp_parser = sub.add_parser("mcp", help="inicia servidor MCP somente-leitura via stdio")
    mcp_parser.add_argument("--corpus", type=Path)
    mcp_parser.add_argument("--index", type=Path, default=Path(".cache/index.sqlite"))

    download = sub.add_parser("download-index")
    download.add_argument("--output", type=Path, default=Path(".cache/index.sqlite"))
    download.add_argument("--tag")

    skills_parser = sub.add_parser("skills", help="lista ou copia as skills instaladas")
    skills_parser.add_argument("--copy", type=Path, metavar="DIR")

    return parser


def command_index(args) -> int:
    callback = _progress if args.progress else None
    result = build_index(
        args.corpus,
        args.output,
        revision(args.corpus),
        entries=(
            (path, blob)
            for path, blob in git_entries(args.corpus)
            if not args.include
            or any(
                path == prefix.rstrip("/") or path.startswith(prefix.rstrip("/") + "/")
                for prefix in args.include
            )
        ),
        progress=callback,
        allow_audit=args.allow_audit,
        max_file_bytes=args.max_file_bytes,
    )
    if args.progress:
        print(f"\r{result['documents']} documentos indexados", file=sys.stderr)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def command_search(args) -> int:
    filters = {
        "tipo": args.tipo,
        "uf": args.uf,
        "ano": args.ano,
        "versao": args.versao,
        "excluir_revogadas": args.excluir_revogadas,
    }
    results = search(
        args.index,
        args.query,
        args.limit,
        args.offset,
        filters,
        mode=args.mode,
        path_prefix=args.path_prefix,
    )
    if args.jsonl:
        for item in results:
            print(json.dumps(item, ensure_ascii=False, default=str))
    else:
        print(json.dumps(results, ensure_ascii=False, default=str, indent=2))
    return 0


def command_info(args) -> int:
    print(json.dumps(index_info(args.index), ensure_ascii=False, indent=2))
    return 0


def command_read(args) -> int:
    if args.index:
        result = read_from_index(args.index, args.path, args.article, args.occurrence)
        print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
        return 0 if result["matches"] else 1
    start_line, end_line = _parse_lines_arg(args.lines)
    current = revision(args.corpus)
    manifest = _manifest_for(args.corpus, [args.path])
    if args.path not in manifest:
        raise ValueError(f"Path not tracked in HEAD: {args.path}")
    result = read_excerpt(
        args.corpus,
        args.path,
        current,
        article=args.article,
        start_line=start_line,
        end_line=end_line,
        blob=manifest[args.path],
    )
    if args.occurrence is not None:
        if args.occurrence < 1:
            raise ValueError("occurrence must be positive")
        result["sections"] = result["sections"][args.occurrence - 1 : args.occurrence]
        result["text"] = "\n\n".join(section["text"] for section in result["sections"])
    print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
    return 0 if result["sections"] else 1


def command_verify(args) -> int:
    current = revision(args.corpus)
    if args.reference is not None:
        raw = (
            sys.stdin.read()
            if str(args.reference) == "-"
            else args.reference.read_text(encoding="utf-8")
        )
        reference = json.loads(raw)
        if not isinstance(reference, dict) or not all(
            isinstance(reference.get(key), str) for key in ("path", "commit", "sha256")
        ):
            raise ValueError("Reference must be an object with path, commit and sha256 strings")
        manifest = _manifest_for(args.corpus, [reference["path"]])
        verified = verify_reference(args.corpus, reference, current, manifest)
        print(json.dumps({"verified": verified}))
        return 0 if verified else 1

    references = _load_references(args.references)
    wanted = {ref.get("path") for ref in references if isinstance(ref, dict)}
    manifest = _manifest_for(args.corpus, wanted)
    result = verify_references(args.corpus, references, current, manifest)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["verified"] else 1


def command_skills(args) -> int:
    root = _skills_root()
    skills = _list_skills(root)
    if args.copy is None:
        print(json.dumps(skills, ensure_ascii=False, indent=2))
        return 0
    args.copy.mkdir(parents=True, exist_ok=True)
    for skill in skills:
        shutil.copytree(skill["path"], args.copy / skill["name"], dirs_exist_ok=True)
    print(json.dumps({"copied": len(skills), "destination": str(args.copy)}, indent=2))
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "download-index":
            from .download import ASSET, CHECKSUM, download_index, release_assets

            assets = release_assets(tag=args.tag)
            result = download_index(assets[ASSET], assets[CHECKSUM], args.output)
            print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
            return 0
        if args.command == "index":
            return command_index(args)
        if args.command == "search":
            return command_search(args)
        if args.command == "article":
            print(
                json.dumps(
                    get_article(args.index, args.path, args.number),
                    ensure_ascii=False,
                    default=str,
                    indent=2,
                )
            )
            return 0
        if args.command == "read":
            return command_read(args)
        if args.command == "info":
            return command_info(args)
        if args.command == "verify":
            return command_verify(args)
        if args.command == "fetch":
            result = fetch_corpus(
                args.corpus,
                args.preset,
                uf=args.uf,
                commit=args.commit,
                upstream_url=args.upstream_url,
                index_output=None if args.no_index else args.index,
            )
            print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
            return 0
        if args.command == "mcp":
            from .mcp_server import serve_stdio

            return serve_stdio(corpus=args.corpus, index=args.index)
        return command_skills(args)
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"Erro: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())


def manifest(root: Path) -> dict:
    """Compatibility helper; prefer streaming git_entries for large checkouts."""
    return dict(git_entries(root))
