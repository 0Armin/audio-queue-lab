"""Reproduce the offline studies in a temporary copy and compare saved outputs."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
STUDIES = {
    'continuity': ['data/continuity/'+name+'.csv' for name in ('summary','replay','stages')] + ['docs/figures/continuity.svg'],
    'queue_study': ['data/model.csv', 'docs/figures/model.svg'],
    'writer_study': ['data/writer.csv'],
    'recovery_study': ['data/recovery.csv'],
    'gap_study': ['data/gaps.csv'],
    'trace_check': ['data/trace_windows.csv', 'data/trace_check.csv', 'docs/figures/trace_check.svg'],
    'restart_study': ['data/restart.csv'],
    'opus_study': ['data/opus_summary.csv'],
    'capture_study': ['data/capture_summary.csv'],
    'duration_study': ['data/duration/'+name+'.csv' for name in ('summary','windows','events')],
    'matched_study': ['data/matched/'+name+'.csv' for name in ('summary','windows','check','clip/summary')] + ['docs/figures/matched.svg'],
    'plot': ['docs/figures/trace.svg', 'docs/figures/reverse.svg'],
    'reserve_plot': ['docs/figures/reserve.svg'],
    'wifi_plot': ['docs/figures/wifi.svg'],
    'fixed_budget': ['data/fixed_budget.csv', 'data/fixed_phases.csv'],
    'baseline': ['data/policies.csv', 'data/overlap.csv', 'data/paired_audit.csv'],
    'overview': ['docs/figures/replay.svg', 'docs/figures/occupancy.svg', 'docs/figures/windows.svg'],
}


def main():
    if not shutil.which('javac') or not shutil.which('java'):
        raise SystemExit('Install JDK 17+ and add java and javac to PATH.')
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)/'study'
        work.mkdir()
        for folder in ('controller','data','analysis'):
            shutil.copytree(ROOT/folder, work/folder, ignore=shutil.ignore_patterns('__pycache__'))
        (work/'docs/figures').mkdir(parents=True)
        classes = work / 'classes'
        classes.mkdir()
        sources = [work / 'controller' / f'{name}.java' for name in ('BurstReserve', 'ReserveTest')]
        subprocess.run(['javac', '-d', classes, *sources], cwd=work, check=True)
        subprocess.run(['java', '-ea', '-cp', classes, 'dev.audioqueue.control.ReserveTest'],
                       cwd=work, check=True)
        checks = ('test_continuity', 'test_analysis', 'test_fixed_budget', 'test_baseline', 'analyze', 'replay', 'reserve', 'wifi')
        for name, outputs in [*((script, []) for script in checks), *STUDIES.items()]:
            for output in outputs:
                (work/output).unlink(missing_ok=True)
            subprocess.run([sys.executable,'-B','analysis/'+name+'.py'],cwd=work,check=True)
            for output in outputs:
                if (work/output).read_text(encoding='utf8') != (ROOT/output).read_text(encoding='utf8'):
                    raise SystemExit('Reproduction mismatch in '+output)
    print('Verified',sum(map(len,STUDIES.values())),'saved outputs, including the README figures.')


if __name__ == '__main__':
    main()
