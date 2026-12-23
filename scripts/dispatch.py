"""Dispatch once. A successful launch without a receipt is not safe to retry."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

BUILD = 'Build Kernel OnePlus.yml'
FIXED = ('FILE', 'SUSFS_CI', 'KPM', 'DYNAMIC_REPO', 'LZ4_UPDATE', 'ZRAM', 'FAST_BUILD', 'LSM_BBG', 'NETFILTER', 'CCM', 'UNICODE_BYPASS', 'SCHED_HMBIRD', 'DROID_SPACES', 'RE_KERNEL', 'SUSFS_DEV', 'SPACE_NOCLEAN', 'BUILD_NOCACHE')
BRANCHES = ('BakaSU', 'FinaSU')


def api(path, payload=None, output=None):
    cmd = ['gh', 'api', '-H', 'X-GitHub-Api-Version: 2026-03-10',
           'repos/' + os.environ['GITHUB_REPOSITORY'] + '/actions/' + path]
    data = None
    if payload is not None:
        cmd += ['-X', 'POST', '--input', '-']
        data = json.dumps(payload).encode()
    if output is not None:
        with output.open('xb') as f:
            subprocess.run(cmd, stdout=f, check=True, timeout=180)
        return
    result = subprocess.run(cmd, input=data, stdout=subprocess.PIPE, check=True, timeout=45)
    return json.loads(result.stdout)


def dispatch(branch, inputs):
    receipt = api('workflows/' + quote(BUILD, safe='') + '/dispatches',
                  {'ref': branch, 'inputs': inputs})
    rid = receipt.get('workflow_run_id')
    if type(rid) is not int or rid <= 0:
        raise ValueError('No workflow_run_id in dispatch receipt; inspect Actions before retrying')
    return rid


def wait_for(runs, seconds):
    deadline = time.monotonic() + seconds
    pending = dict(runs)
    while pending:
        for branch, rid in list(pending.items()):
            if time.monotonic() >= deadline:
                raise TimeoutError('Runs not confirmed: ' + str(pending))
            try:
                run = api(f'runs/{rid}')
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                print(f'::warning::{branch}: status unavailable for {rid}')
                continue
            if (run.get('id'), run.get('head_branch'), run.get('event'), run.get('path')) != (
                    rid, branch, 'workflow_dispatch', '.github/workflows/' + BUILD):
                raise ValueError(f'Unexpected run identity: {branch} {rid}')
            if run.get('status') == 'completed':
                if run.get('conclusion') != 'success':
                    raise RuntimeError(f'{branch} {rid}: {run.get("conclusion")}')
                del pending[branch]
        if pending:
            time.sleep(min(10 if 'probe' in runs else 45, max(0,deadline-time.monotonic())))


def collect(runs, directory):
    directory.mkdir(exist_ok=False)
    for branch, rid in runs.items():
        result = api(f'runs/{rid}/artifacts?per_page=100')
        items = result['artifacts']
        if not items or len(items) != result['total_count']:
            raise ValueError(f'Empty or incomplete artifact list for {branch} {rid}')
        for item in items:
            name, aid = item['name'], item['id']
            if not name or Path(name).name != name or item['expired'] or type(aid) is not int:
                raise ValueError(f'Invalid artifact for {branch} {rid}')
            dest = directory / f'{branch}__{name}.zip'
            temp = dest.with_suffix('.part')
            if dest.exists():
                raise ValueError('Duplicate artifact name')
            api(f'artifacts/{aid}/zip', output=temp)
            if not temp.stat().st_size:
                raise ValueError(f'Empty download: {aid}')
            temp.replace(dest)


def main(probe=False):
    ref = os.environ['GITHUB_REF']
    if ref != ('refs/heads/probe' if probe else 'refs/heads/schedule'):
        raise ValueError('Unexpected control branch: ' + ref)
    runs = {}
    requested = (('probe',) if probe else tuple(x for x in os.environ.get('BUILD_BRANCHES','').split(',') if x))
    if not probe and (not requested or any(x not in BRANCHES for x in requested) or len(set(requested)) != len(requested)):
        raise ValueError('BUILD_BRANCHES must be a non-empty unique subset of BakaSU,FinaSU')
    with Path('runs.txt').open('x') as log:
        for branch in requested:
            inputs = {k: os.environ['P_'+k] for k in FIXED}
            inputs.update(BUILD_TIME=os.environ['BT'], SUFFIX=os.environ['SUFFIX'],
                          RESUBLEVEL=os.environ['SUB'],
                          KSU_META='master/dev/Numbersf/' if branch=='FinaSU' else 'main/main/Numbersf/')
            if not all(inputs[k].strip() for k in ('BUILD_TIME','SUFFIX','RESUBLEVEL')):
                raise ValueError('Missing build parameters')
            rid = dispatch(branch, inputs)
            if rid in runs.values():
                raise ValueError('Duplicate dispatch receipt')
            runs[branch] = rid
            print(f'{branch}={rid}', file=log, flush=True)
            print(f'{branch}={rid}', flush=True)
    wait_for(runs, 300 if probe else 4500)
    if probe or os.environ['MODE']=='matched':
        collect(runs, Path('rel'))
    elif os.environ['MODE']!='fallback':
        raise ValueError('Unexpected mode')


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['--probe']):
        raise SystemExit('Only --probe is supported')
    main(bool(sys.argv[1:]))
