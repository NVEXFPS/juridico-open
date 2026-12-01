import os
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest
import yaml

class WorkflowTests(unittest.TestCase):
 def test_existing_branch_recovers_missing_pr(self):
  workflow=Path(os.environ.get('WORKFLOW_UNDER_TEST',Path(__file__).resolve().parents[1]/'.github/workflows/sync-upstream.yml'))
  steps=yaml.safe_load(workflow.read_text())['jobs']['update']['steps']
  script=next(s['run'] for s in steps if s.get('name')=='Open update PR')
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);(root/'.cache').mkdir();(root/'.cache/sync-report.json').write_text('{"new_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}')
   bin=root/'bin';bin.mkdir();(bin/'python').symlink_to(sys.executable)
   (bin/'git').write_text('#!/bin/sh\nif [ "$1" = diff ]; then exit 1; fi\nexit 0\n')
   (bin/'gh').write_text('#!/bin/sh\necho "$*" >> "$GH_LOG"\nif [ "$2" = list ]; then echo "$PR_COUNT"; fi\n')
   for path in bin.iterdir(): path.chmod(0o755)
   log=root/'gh.log';env=dict(os.environ,PATH=str(bin)+os.pathsep+os.environ['PATH'],GH_LOG=str(log),PR_COUNT='0')
   subprocess.run(['bash','-e','-c',script],cwd=root,env=env,check=True,capture_output=True)
   self.assertIn('pr create',log.read_text())
   log.unlink();env['PR_COUNT']='1'
   subprocess.run(['bash','-e','-c',script],cwd=root,env=env,check=True,capture_output=True)
   self.assertNotIn('pr create',log.read_text())
