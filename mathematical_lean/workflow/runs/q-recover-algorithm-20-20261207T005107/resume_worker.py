"""Detached local worker for this already-authorized capped campaign."""
from pathlib import Path
import os
import runpy
import sys

campaign = Path(__file__).resolve().parent
project = campaign.parents[2]
os.chdir(project)
sys.path.insert(0, str(project))
sys.stdout = (campaign / 'runner-detached.stdout.log').open('a', encoding='utf-8', buffering=1)
sys.stderr = (campaign / 'runner-detached.stderr.log').open('a', encoding='utf-8', buffering=1)
sys.argv = ['workflow.q_campaign', 'resume', str(campaign)]
runpy.run_module('workflow.q_campaign', run_name='__main__')
