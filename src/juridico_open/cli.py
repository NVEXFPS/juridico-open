import argparse
import json
from pathlib import Path
import subprocess
import sqlite3
from .core import build_index, search, verify_reference, get_article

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

def main():
    parser = argparse.ArgumentParser(description='Busca jurídica com proveniência; não certifica vigência.')
    sub = parser.add_subparsers(dest='command',required=True)
    i=sub.add_parser('index');i.add_argument('--corpus',type=Path,required=True);i.add_argument('--output',type=Path,required=True)
    s=sub.add_parser('search');s.add_argument('--index',type=Path,required=True);s.add_argument('--query',required=True);s.add_argument('--limit',type=int,default=10)
    a=sub.add_parser('article');a.add_argument('--index',type=Path,required=True);a.add_argument('--path',required=True);a.add_argument('--number',required=True)
    v=sub.add_parser('verify');v.add_argument('--corpus',type=Path,required=True);v.add_argument('--reference',type=Path,required=True)
    args=parser.parse_args()
    try:
        if args.command=='index': result=build_index(args.corpus,args.output,revision(args.corpus),manifest(args.corpus))
        elif args.command=='search': result=search(args.index,args.query,args.limit)
        elif args.command=='article': result=get_article(args.index,args.path,args.number)
        else:
            ref=json.loads(args.reference.read_text())
            if not isinstance(ref,dict) or not all(isinstance(ref.get(k),str) for k in ('path','commit','sha256')):
                raise ValueError('Reference must be an object with path, commit and sha256 strings')
            result={'verified':verify_reference(args.corpus,ref,revision(args.corpus),manifest(args.corpus))}
            print(json.dumps(result));return 0 if result['verified'] else 1
        print(json.dumps(result,ensure_ascii=False,default=str,indent=2));return 0
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Erro: {exc}\n')
if __name__=='__main__': raise SystemExit(main())
