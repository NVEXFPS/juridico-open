import argparse
import json
from pathlib import Path
import subprocess
import sys
import sqlite3
from . import __version__
from .core import build_index, read_document, search, verify_reference

def revision(root):
    top = subprocess.check_output(['git','-C',str(root),'rev-parse','--show-toplevel'],text=True).strip()
    if Path(top).resolve() != root.resolve():
        raise ValueError('Corpus must be a Git checkout root')
    status = subprocess.check_output(['git','-C',str(root),'status','--porcelain'],text=True)
    if status.strip():
        raise ValueError('Corpus checkout is dirty')
    return subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()

def manifest(root):
    entries = subprocess.check_output(['git','-C',str(root),'ls-tree','-r','-z','HEAD']).split(b'\0')
    result = {}
    for entry in entries:
        if not entry:
            continue
        header, path = entry.split(b'\t',1)
        mode, kind, blob = header.split()
        if kind == b'blob':
            result[path.decode('utf-8')] = blob.decode('ascii')
    return result

def load_reference(source):
    raw = sys.stdin.read() if source == '-' else Path(source).read_text()
    ref = json.loads(raw)
    if not isinstance(ref,dict) or not all(isinstance(ref.get(k),str) for k in ('path','commit','sha256')):
        raise ValueError('Reference must be an object with path, commit and sha256 strings')
    return ref

def main():
    parser = argparse.ArgumentParser(description='Busca jurídica com proveniência; não certifica vigência.')
    parser.add_argument('--version', action='version', version=f'juridico-open {__version__}')
    sub = parser.add_subparsers(dest='command',required=True)
    i=sub.add_parser('index');i.add_argument('--corpus',type=Path,required=True);i.add_argument('--output',type=Path,required=True)
    s=sub.add_parser('search');s.add_argument('--index',type=Path,required=True);s.add_argument('--query',required=True);s.add_argument('--limit',type=int,default=10)
    v=sub.add_parser('verify');v.add_argument('--corpus',type=Path,required=True);v.add_argument('--reference',required=True,help='JSON file path or - for stdin')
    r=sub.add_parser('read');r.add_argument('--corpus',type=Path,required=True);r.add_argument('--path',required=True)
    args=parser.parse_args()
    try:
        if args.command=='index': result=build_index(args.corpus,args.output,revision(args.corpus),manifest(args.corpus))
        elif args.command=='search': result=search(args.index,args.query,args.limit)
        elif args.command=='read':
            head=revision(args.corpus); blobs=manifest(args.corpus)
            if args.path not in blobs:
                raise ValueError(f'Not in Git revision: {args.path}')
            result=read_document(args.corpus,args.path,head,blobs[args.path])
            print(json.dumps(result,ensure_ascii=False,default=str,indent=2));return 0
        else:
            ref=load_reference(args.reference)
            result={'verified':verify_reference(args.corpus,ref,revision(args.corpus),manifest(args.corpus))}
            print(json.dumps(result));return 0 if result['verified'] else 1
        print(json.dumps(result,ensure_ascii=False,default=str,indent=2));return 0
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        parser.exit(2, f'Erro: {exc}\n')
if __name__=='__main__': raise SystemExit(main())
