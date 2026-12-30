"""Collect only public counters. Never evaluate scripts or copy remote markup."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
import os
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPO = 'thedotmack/claude-mem'
QUERY = 'is:pr is:merged author:Screddyice'
NPM = 'https://api.npmjs.org/downloads/point/'
RANK = 'https://www.star-history.com/' + REPO
ROOT = Path(__file__).resolve().parents[1]
BEGIN, END = '<!-- cmem:start -->', '<!-- cmem:end -->'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def count(n):
    require(type(n) is int and 0 < n <= 10**12, 'Invalid counter')
    return n


def get(url):
    headers = {'User-Agent': 'Screddyice-profile-stats/1.0'}
    if url.startswith('https://api.github.com/') and os.getenv('GH_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=20) as response:
                body = response.read(2_000_000).decode()
            return body if url == RANK + '/' else json.loads(body)
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def history(html, today, previous):
    raw = html.split('window.__STATIC_PROPS__=', 1)
    require(len(raw) == 2, 'Missing Star History data')
    data = json.JSONDecoder().raw_decode(raw[1].lstrip())[0]
    require(data['repo']['name'] == REPO and data['trending'], 'Unexpected history')
    days = set(previous)
    for entry in data['trending']:
        if entry['language'] is None and entry['rank'] == 1:
            day = date.fromisoformat(entry['date'])
            require(date(2025, 8, 31) <= day <= today, 'Invalid trending date')
            days.add(day.isoformat())
    return count(data['repo']['rank']), sorted(days)


def collect(old, today, read=get):
    repo = read('https://api.github.com/repos/' + REPO)
    require(repo['full_name'] == REPO, 'Wrong GitHub repository')
    results = read('https://api.github.com/search/issues?' + urlencode({
        'q': f'repo:{REPO} {QUERY}', 'per_page': 1}))
    require(results['incomplete_results'] is False, 'Incomplete contribution search')
    rank, days = history(read(RANK + '/'), today, old['topDays'])
    # Add only completed npm days so January never resets the milestone.
    latest = read(NPM + 'last-day/claude-mem')
    end = date.fromisoformat(latest['end'])
    start = date.fromisoformat(old['through']) + timedelta(days=1)
    require(latest['package'] == 'claude-mem' and latest['start'] == latest['end']
            and today - timedelta(days=4) <= end < today and end >= start - timedelta(days=1),
            'npm has stale or inconsistent coverage')
    downloads = old['downloads']
    while start <= end:
        stop = min(start + timedelta(days=89), end)
        chunk = read(f'{NPM}{start}:{stop}/claude-mem')
        require((chunk['package'], chunk['start'], chunk['end']) ==
                ('claude-mem', str(start), str(stop)), 'Incomplete npm period')
        downloads += count(chunk['downloads'])
        start = stop + timedelta(days=1)
    data = dict(asOf=str(today), through=str(end), downloads=count(downloads),
                stars=count(repo['stargazers_count']), forks=count(repo['forks_count']),
                merged=count(results['total_count']), rank=rank, topDays=days)
    require(data['asOf'] >= old['asOf'] and data['merged'] >= old['merged']
            and len(days) >= 11, 'Regressing snapshot')
    for key in ('stars', 'forks'):
        require(data[key] >= old[key] * 0.9, 'Unexpected GitHub drop')
    return data


def compact(n):
    return f'{n // 1000}K+'


def render(text, data):
    require(text.count(BEGIN) == text.count(END) == 1 and text.index(BEGIN) < text.index(END),
            'Expected one bounded milestone block')
    day = date.fromisoformat(data['asOf'])
    period = 'in 2026' if data['through'].startswith('2026-') else 'since January 2026'
    npm = f"{NPM}2026-01-01:{data['through']}/claude-mem"
    prs = f'https://github.com/{REPO}/pulls?q=' + QUERY.replace(':', '%3A').replace(' ', '+')
    checked = ''
    if 'checkedAt' in data:
        instant = datetime.strptime(data['checkedAt'], '%Y-%m-%dT%H:%M:%SZ')
        checked = f' "Checked {instant:%Y-%m-%d %H:%M:%S} UTC"'
    section = f"""**{data['downloads'] // 100000 / 10:.1f}M+** [npm downloads {period}]({npm}) · **{compact(data['stars'])}**&nbsp;GitHub&nbsp;stars · **{compact(data['forks'])}**&nbsp;forks

Claude-Mem hit **#1 on GitHub Trending** across all languages on **{len(data['topDays'])} separate days**. On {day:%B} {day.day}, {day.year}, [Star History]({RANK}{checked}) ranked it **#{data['rank']} worldwide**.

One of my [{data['merged']} merged pull requests]({prs}) lets developers choose which folders get a shared TeamBrain brief."""
    return text.split(BEGIN)[0] + BEGIN + '\n\n' + section + '\n\n' + END + text.split(END)[1]


def badge(label, value, width, split):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20">
  <path fill="#151822" d="M0 0h{split}v20H0z"/>
  <path fill="#b65016" d="M{split} 0H{width}v20H{split}z"/>
  <g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" text-anchor="middle">
    <text x="{split/2}" y="14">{label}</text>
    <text x="{(width+split)/2}" y="14" textLength="{width-split-5}" lengthAdjust="spacingAndGlyphs">{compact(value)}</text>
  </g>
</svg>
"""


def files(text, data):
    return {'README.md': render(text, data), 'cmem.json': json.dumps(data, indent=2) + '\n',
            'buttons/stars.svg': badge('Claude-Mem', data['stars'], 116, 79),
            'buttons/forks.svg': badge('Forks', data['forks'], 70, 39)}


if __name__ == '__main__':
    old = json.loads((ROOT / 'cmem.json').read_text())
    new = collect(old, datetime.now(timezone.utc).date())
    for name, value in files((ROOT / 'README.md').read_text(), new).items():
        (ROOT / name).write_text(value)
