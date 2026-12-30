"""Refresh one profile via an isolated, SHA-checked pull request."""
import base64
from datetime import datetime, timezone
import json
import os
import subprocess
import time

from cmem import collect, files, require

PROFILE = 'Screddyice/Screddyice'


def api(path, method='GET', **fields):
    cmd = ['gh', 'api', '--method', method, f'repos/{PROFILE}/{path}']
    if fields:
        cmd += ['--input', '-']
    raw = subprocess.run(cmd, input=json.dumps(fields), text=True, capture_output=True, timeout=45)
    if raw.returncode:
        raise RuntimeError(f'GitHub {method} {path} failed ({raw.returncode})')
    return json.loads(raw.stdout)


def content(path, sha):
    item = api(f'contents/{path}?ref={sha}')
    require(item['type'] == 'file' and item['size'] < 100_000, 'Unexpected input')
    return base64.b64decode(item['content']).decode()


def publish():
    base = api('branches/main')['commit']
    sha = base['sha']
    now = datetime.now(timezone.utc)
    today = now.date()
    old = json.loads(content('cmem.json', sha))
    if old['asOf'] == str(today) and os.getenv('GITHUB_EVENT_NAME') != 'workflow_dispatch':
        print('Already updated', today)
        return
    text = content('README.md', sha)
    new = collect(old, today)
    new['checkedAt'] = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    outputs = files(text, new)
    if outputs['README.md'] == text:
        print('Profile is current')
        return
    require(set(outputs) == {'cmem.json', 'README.md', 'buttons/stars.svg', 'buttons/forks.svg'},
            'Unexpected output')
    branch = f'feat/fe-cmem-{today}-{sha[:8]}'
    title = f'docs: refresh Claude-Mem milestones for {today}'
    body = 'Update the shared profile snapshot from GitHub, npm and Star History. Keep all other profile content unchanged.'
    # Only data files from this fixed list are written. Remote code never runs.
    tree = api('git/trees', 'POST', base_tree=base['commit']['tree']['sha'], tree=[
        dict(path=name, mode='100644', type='blob', content=value)
        for name, value in outputs.items()])
    revision = api('git/commits', 'POST', message=title + '\n\n' + body,
                   tree=tree['sha'], parents=[sha])['sha']
    require(api('branches/main')['commit']['sha'] == sha, 'Main advanced')
    api('git/refs', 'POST', ref='refs/heads/' + branch, sha=revision)
    pr = api('pulls', 'POST', title=title, body=body, head=branch, base='main')
    print(pr['html_url'], flush=True)
    path = f"pulls/{pr['number']}"
    for _ in range(24):
        current = api(path)
        require(current['base']['sha'] == sha and current['head']['sha'] == revision
                and current['state'] == 'open' and current['commits'] == 1, 'PR changed')
        if current['mergeable_state'] == 'clean' and current['mergeable']:
            break
        time.sleep(5)
    else:
        raise RuntimeError('Review required or merge checks not clean')
    paths = {entry['filename'] for entry in api(path + '/files')}
    require({'README.md', 'cmem.json'} <= paths <= set(outputs), 'Unexpected diff')
    checks = api(f'commits/{revision}/check-runs?per_page=100')
    require(checks['total_count'] == len(checks['check_runs']) and
            all(c['conclusion'] == 'success' for c in checks['check_runs']), 'Check not green')
    status = api(f'commits/{revision}/status')
    require(status['total_count'] == 0 or status['state'] == 'success', 'Status not green')
    result = api(path + '/merge', 'PUT', sha=revision, merge_method='squash',
                 commit_title=title + f" (#{pr['number']})", commit_message=body)
    require(result['merged'], 'Merge failed')
    for name, value in outputs.items():
        require(content(name, result['sha']) == value, 'Post-merge mismatch')
    print('Verified', result['sha'], new['asOf'])


if __name__ == '__main__':
    publish()
