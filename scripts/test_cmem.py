from datetime import date, timedelta
import json
import unittest
from cmem import BEGIN, END, REPO, ROOT, collect, files, history, render


class Refresh(unittest.TestCase):
    def setUp(self):
        self.old = json.loads((ROOT / 'cmem.json').read_text())
        self.text = (ROOT / 'README.md').read_text()
        self.last = date.fromisoformat(self.old['through']) + timedelta(days=1)
        self.today = self.last + timedelta(days=1)
        self.html = 'window.__STATIC_PROPS__=' + json.dumps({
            'repo': {'name': REPO, 'rank': 99}, 'trending': [
                {'date': str(self.last), 'language': None, 'rank': 1},
                {'date': str(self.last), 'language': None, 'rank': 1},
                {'date': str(self.today), 'language': 'python', 'rank': 1},
                {'date': str(self.today), 'language': None, 'rank': 2}]}) + '</script>'
        self.search = {'incomplete_results': False, 'total_count': self.old['merged'] + 1}

    def read(self, url):
        if 'repos/' in url:
            return dict(full_name=REPO, stargazers_count=self.old['stars'] + 2000,
                        forks_count=self.old['forks'] + 5)
        if 'search/' in url:
            self.assertIn('author%3AScreddyice', url)
            return self.search
        if 'star-history' in url:
            return self.html
        self.assertTrue('last-day' in url or f'{self.last}:{self.last}' in url)
        return dict(package='claude-mem', downloads=900, start=str(self.last), end=str(self.last))

    def test_snapshot_matches_all_outputs(self):
        for name, expected in files(self.text, self.old).items():
            self.assertEqual((ROOT / name).read_text(), expected)

    def test_counts_unique_days_and_non_overlapping_downloads(self):
        old = {**self.old, 'topDays': [d for d in self.old['topDays'] if d != str(self.last)]}
        new = collect(old, self.today, self.read)
        self.assertEqual(new['downloads'], old['downloads'] + 900)
        self.assertEqual(len(new['topDays']), len(old['topDays']) + 1)
        self.assertEqual(new['rank'], 99)
        self.assertEqual(new['merged'], old['merged'] + 1)
        self.assertEqual(collect(new, self.today, self.read), new)
        text = render(self.text, new)
        self.assertEqual(text.split(BEGIN)[0], self.text.split(BEGIN)[0])
        self.assertEqual(text.split(END)[1], self.text.split(END)[1])
        self.assertIn('#99 worldwide', text)
        self.assertIn('since January 2026', render(text, dict(new, through='2027-01-01')))

    def test_bad_data_and_missing_markers_fail_closed(self):
        self.search['incomplete_results'] = True
        with self.assertRaises(ValueError):
            collect(self.old, self.today, self.read)
        with self.assertRaises(ValueError):
            history('not data', self.today, [])
        with self.assertRaises(ValueError):
            render(self.text + END, self.old)
        with self.assertRaises(ValueError):
            render('no boundaries', self.old)


if __name__ == '__main__':
    unittest.main()
