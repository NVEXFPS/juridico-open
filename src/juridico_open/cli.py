import argparse
import json
from pathlib import Path
import sqlite3
import subprocess

from .core import SEARCH_MODES, build_index, index_info, read_article, read_from_index, search, verify_reference


def revision(root: Path) -> str:
    top = subprocess.check_output(['git', '-C', str(root), 'rev-parse', '--show-toplevel'], text=True).strip()
    if Path(top).resolve() != root.resolve():
        raise ValueError('Corpus must be a Git checkout root')
    status = subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain'], text=True)
    if status.strip():
        raise ValueError('Corpus checkout is dirty')
    return subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()


def manifest(root: Path) -> dict:
    entries = subprocess.check_output(['git', '-C', str(root), 'ls-tree', '-r', '-z', 'HEAD']).split(b'\0')
    result = {}
    for entry in entries:
        if not entry:
            continue
        header, path = entry.split(b'\t', 1)
        _mode, kind, blob = header.split()
        if kind == b'blob':
            result[path.decode('utf-8')] = blob.decode('ascii')
    return result


def validate_reference(ref) -> dict:
    if not isinstance(ref, dict) or not all(isinstance(ref.get(k), str) for k in ('path', 'commit', 'sha256')):
        raise ValueError('Reference must be an object with path, commit and sha256 strings')
    return ref


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Busca jurídica com proveniência; não certifica vigência.')
    sub = parser.add_subparsers(dest='command', required=True)

    index = sub.add_parser('index', help='Indexa o acervo por artigo')
    index.add_argument('--corpus', type=Path, required=True)
    index.add_argument('--output', type=Path, required=True)
    index.add_argument('--include', action='append', metavar='PREFIXO',
                       help='Indexa só caminhos sob este prefixo (repetível), ex.: federal')
    index.add_argument('--include-staging', action='store_true',
                       help='Inclui pastas de trabalho do upstream (_fonte, _candidatos...), excluídas por padrão')

    find = sub.add_parser('search', help='Busca literal; cada resultado é um artigo')
    find.add_argument('--index', type=Path, required=True)
    find.add_argument('--query', required=True)
    find.add_argument('--limit', type=int, default=10)
    find.add_argument('--mode', choices=SEARCH_MODES, default='all',
                      help='all: todas as palavras; any: qualquer palavra; phrase: frase exata')
    find.add_argument('--path', help='Restringe a um prefixo de caminho, ex.: federal/leis-ordinarias/1990/lei-8078')

    read = sub.add_parser('read', help='Lê um artigo completo (ou lista os artigos) de uma norma')
    source = read.add_mutually_exclusive_group(required=True)
    source.add_argument('--corpus', type=Path, help='Checkout do acervo (confere o arquivo no Git)')
    source.add_argument('--index', type=Path, help='Só o índice (texto capturado na indexação)')
    read.add_argument('--path', required=True)
    read.add_argument('--article', help='Ex.: 7, 510-A, 1.052; omita para listar artigos')
    read.add_argument('--occurrence', type=int, help='Quando a numeração reinicia no arquivo (ex.: ADCT)')

    verify = sub.add_parser('verify', help='Confere integridade e revisão de uma referência')
    verify.add_argument('--corpus', type=Path, required=True)
    verify.add_argument('--reference', type=Path, required=True)

    download = sub.add_parser('download-index', help='Baixa o índice pronto publicado nas releases')
    download.add_argument('--output', type=Path, default=Path('.cache/index.sqlite'))
    download.add_argument('--tag', help='Release específica (padrão: a mais recente indice-*)')

    info = sub.add_parser('info', help='Mostra revisão e contagens do índice')
    info.add_argument('--index', type=Path, required=True)

    mcp = sub.add_parser('mcp', help='Servidor MCP somente leitura (stdio) para agentes')
    mcp.add_argument('--index', type=Path, required=True)
    mcp.add_argument('--corpus', type=Path,
                     help='Checkout do acervo; sem ele, lê artigos do índice e não verifica referências')
    return parser


def run(args) -> object:
    if args.command == 'index':
        return build_index(args.corpus, args.output, revision(args.corpus), manifest(args.corpus),
                           include=args.include, include_staging=args.include_staging)
    if args.command == 'search':
        return search(args.index, args.query, args.limit, args.mode, args.path)
    if args.command == 'info':
        return index_info(args.index)
    if args.command == 'download-index':
        from .download import CHECKSUM, ASSET, download_index, release_assets
        assets = release_assets(tag=args.tag)
        if ASSET not in assets or CHECKSUM not in assets:
            raise ValueError(f"Release {assets['tag']} has no index asset")
        result = download_index(assets[ASSET], assets[CHECKSUM], args.output)
        return dict(result, tag=assets['tag'], **index_info(args.output))
    if args.command == 'read' and args.index:
        return read_from_index(args.index, args.path, args.article, args.occurrence)
    if args.command == 'read':
        files = manifest(args.corpus)
        if args.path not in files:
            raise ValueError(f'Path not in corpus revision: {args.path}')
        return read_article(args.corpus, args.path, revision(args.corpus), args.article,
                            files[args.path], args.occurrence)
    raise ValueError(f'Unknown command: {args.command}')


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == 'mcp':
            from .mcp_server import serve
            return serve(args.index, args.corpus)
        if args.command == 'verify':
            ref = validate_reference(json.loads(args.reference.read_text()))
            result = {'verified': verify_reference(args.corpus, ref, revision(args.corpus), manifest(args.corpus))}
            print(json.dumps(result))
            return 0 if result['verified'] else 1
        result = run(args)
        if args.command == 'read' and args.article and not result['matches']:
            print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
            return 1
        print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
        return 0
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Erro: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
