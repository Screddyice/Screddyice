from datetime import date, datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch
from cmem import ROOT
import publish


class Publish(unittest.TestCase):
    def setUp(self):
        self.snapshot = json.loads((ROOT / 'cmem.json').read_text())
        self.paths = {'README.md', 'cmem.json'}
        self.calls = []
        self.head = 'generated'
        self.checks = []

    def api(self, path, method='GET', **kwargs):
        self.calls.append((path, method))
        if path == 'branches/main':
            return {'commit': {'sha': 'old', 'commit': {'tree': {'sha': 'tree'}}}}
        if path == 'git/trees':
            self.content = {f['path']: f['content'] for f in kwargs['tree']}
            return {'sha': 'newtree'}
        if path == 'git/commits':
            return {'sha': 'generated'}
        if path == 'git/refs':
            return {}
        if path == 'pulls':
            return {'html_url': 'test pull', 'number': 5}
        if path == 'pulls/5':
            return dict(base={'sha': 'old'}, head={'sha': self.head}, state='open',
                        commits=1, mergeable=True, mergeable_state='clean')
        if path == 'pulls/5/files':
            return [{'filename': name} for name in self.paths]
        if 'check-runs' in path:
            return dict(total_count=len(self.checks), check_runs=self.checks)
        if path.endswith('/status'):
            return {'total_count': 0}
        if path == 'pulls/5/merge':
            self.assertEqual(kwargs['sha'], 'generated')
            return dict(merged=True, sha='final')
        self.fail(path)

    def run_job(self):
        def read(path, sha):
            if sha == 'final':
                return self.content[path]
            if path == 'cmem.json':
                return json.dumps({**self.snapshot, 'asOf': str(date.today() - timedelta(days=2))})
            return (ROOT / path).read_text()
        with patch.object(publish, 'api', self.api), patch.object(publish, 'content', read), \
                patch.object(publish, 'collect', return_value=self.snapshot):
            publish.publish()

    def test_same_day_retries_skip_unless_forced(self):
        snapshot = json.dumps(dict(asOf=str(datetime.now(timezone.utc).date())))
        with patch.object(publish, 'api', self.api), patch.object(publish, 'content', return_value=snapshot), \
                patch.object(publish, 'collect', side_effect=RuntimeError('collecting')):
            with patch.dict('os.environ', FORCE_REFRESH='false'):
                publish.publish()
            with patch.dict('os.environ', FORCE_REFRESH='true'):
                with self.assertRaisesRegex(RuntimeError, 'collecting'):
                    publish.publish()
        self.assertTrue(all(method == 'GET' for _, method in self.calls))

    def test_refresh(self):
        self.run_job()
        self.assertIn(('pulls/5/merge', 'PUT'), self.calls)

    def test_refuses_unrelated_files(self):
        self.paths.add('scripts/publish.py')
        with self.assertRaisesRegex(ValueError, 'Unexpected diff'):
            self.run_job()

    def test_refuses_replaced_branch(self):
        self.head = 'different'
        with self.assertRaisesRegex(ValueError, 'PR changed'):
            self.run_job()

    def test_refuses_failed_or_skipped_checks(self):
        for status in ['failure', 'skipped', None]:
            self.checks = [{'conclusion': status}]
            with self.assertRaisesRegex(ValueError, 'Check not green'):
                self.run_job()
