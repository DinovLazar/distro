"""Regression coverage for concurrent automation announcements and widget cleanup."""
import importlib.util
import importlib.machinery
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
def load(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module

class AuditRegressions(unittest.TestCase):
    def test_concurrent_goals_keep_every_run(self):
        plugin = load('system_files/usr/share/wisp/hermes-plugins/wisp-goals/__init__.py', 'audit_goals')
        with tempfile.TemporaryDirectory() as tmp, patch.object(plugin, 'runtime_dir', return_value=Path(tmp)):
            with ThreadPoolExecutor(max_workers=12) as pool:
                list(pool.map(lambda i: plugin.announce(f'chat-{i}', f'run-{i}', 'Goal'), range(20)))
            runs = json.loads((Path(tmp) / 'auto-runs.json').read_text())['runs']
            self.assertEqual({r['run'] for r in runs}, {f'run-{i}' for i in range(20)})
            self.assertEqual(list(Path(tmp).glob('.auto-runs.*')), [])

    def test_widget_cleanup_preserves_other_chats_and_future_versions(self):
        helper = load('system_files/usr/libexec/wisp/wisp-projects-folder', 'audit_projects')
        with tempfile.TemporaryDirectory() as tmp, patch.object(helper, 'CONFIG', Path(tmp)):
            path = Path(tmp) / 'wisp/projects.json'; path.parent.mkdir()
            data = {'version': 1, 'projects': [{'id':'p', 'chats':['A','B']}]}
            path.write_text(json.dumps(data)); helper.forget_chat('A')
            self.assertEqual(json.loads(path.read_text())['projects'][0]['chats'], ['B'])
            data['version'] = 2; path.write_text(json.dumps(data)); before = path.read_bytes()
            with self.assertRaises(ValueError): helper.forget_chat('B')
            self.assertEqual(path.read_bytes(), before)
