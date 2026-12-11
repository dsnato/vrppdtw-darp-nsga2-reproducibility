"""Tests for the guarded launcher's checks only (nothing is launched).

Session folders are synthetic, in a temporary directory; the real v4 protocol
folder is only read.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from experiments.ieee_access_readiness_review import lancar_bloco_campanha_v4_20261205 as L


def fake_session(root, name, passed, halted=False):
    s = root / name
    s.mkdir()
    with (s / 'ledger.jsonl').open('w', encoding='utf-8') as f:
        for pos in passed:
            f.write(json.dumps({'event': 'audit', 'position': pos, 'passed': True}) + '\n')
    if halted:
        (s / 'halt.json').write_text('{}', encoding='utf-8')


class LauncherChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sessions = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, start, n=5, name='novo'):
        return L.check(start, n, name, sessions_dir=self.sessions)

    def test_first_block_dry_run_ok(self):
        out = self.check(1, 10)
        self.assertTrue(out['ok'], out['problems'])
        self.assertEqual([b[0] for b in out['block']], list(range(1, 11)))

    def test_start_must_be_next_position(self):
        self.assertFalse(self.check(2)['ok'])
        fake_session(self.sessions, 'bloco_001', range(1, 11))
        self.assertFalse(self.check(1)['ok'])
        self.assertFalse(self.check(12)['ok'])
        self.assertTrue(self.check(11)['ok'])

    def test_halted_session_blocks(self):
        fake_session(self.sessions, 'bloco_001', range(1, 4), halted=True)
        out = self.check(4)
        self.assertFalse(out['ok'])
        self.assertTrue(any('halted' in p for p in out['problems']))

    def test_gap_or_duplicate_blocks(self):
        fake_session(self.sessions, 'a', [1, 2, 4])
        self.assertFalse(self.check(5)['ok'])
        fake_session(self.sessions, 'b', [2])
        self.assertTrue(any('more than once' in p for p in self.check(5)['problems']))

    def test_existing_session_and_bad_names_block(self):
        (self.sessions / 'novo').mkdir()
        self.assertFalse(self.check(1)['ok'])
        self.assertFalse(L.check(1, 5, '../fora', sessions_dir=self.sessions)['ok'])
        self.assertFalse(L.check(1, 0, 'x', sessions_dir=self.sessions)['ok'])

    def test_wrong_master_or_interpreter_blocks(self):
        self.assertFalse(L.check(1, 5, 'x', sessions_dir=self.sessions, master_sha='0' * 64)['ok'])
        self.assertFalse(L.check(1, 5, 'x', sessions_dir=self.sessions, python_version='0.0.0')['ok'])

    def test_dry_run_launches_nothing(self):
        before = sorted(p.name for p in (L.REVIEW / 'canonical_claims_experimental').glob('*'))
        code = L.main(['--inicio', '1', '--n', '3', '--sessao', 'teste_simulacao'])
        self.assertEqual(code, 0)
        self.assertFalse((L.SESSIONS / 'teste_simulacao').exists())
        self.assertEqual(before, sorted(p.name for p in (L.REVIEW / 'canonical_claims_experimental').glob('*')))


def halted_session(root, name, passed, pos, *, reason, audit_status=None, provisional=None):
    fake_session(root, name, passed)
    s = root / name
    (s / 'halt.json').write_text(json.dumps({'position': pos, 'reason': reason}), encoding='utf-8')
    if provisional:
        (s / f'{pos:03d}_attempt1').mkdir()
        (s / f'{pos:03d}_attempt1' / 'outcome.json').write_text(
            json.dumps({'provisional_outcome': provisional}), encoding='utf-8')
    if audit_status:
        (s / f'{pos:03d}_audit.json').write_text(
            json.dumps({'analysis_row': {'status': audit_status}}), encoding='utf-8')
    return s


class InspectionRule(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sessions = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, start):
        return L.check(start, 5, 'novo', sessions_dir=self.sessions)

    def test_final_outcomes_resolve_halt_and_continue_next(self):
        cases = {'no_feasible': dict(reason='audit_failed', audit_status='no_feasible'),
                 'primary_out_of_bounds': dict(reason='audit_failed', audit_status='out_of_bounds'),
                 'budget_incomplete': dict(reason='audit_failed', audit_status='incomplete'),
                 'timeout': dict(reason='attempt_not_completed', provisional='timeout')}
        for cls, kw in cases.items():
            with self.subTest(cls):
                for p in list(self.sessions.iterdir()):
                    import shutil; shutil.rmtree(p)
                s = halted_session(self.sessions, 'bloco_001', range(1, 4), 4, **kw)
                self.assertFalse(self.check(5)['ok'])  # no inspection yet
                L.registrar_inspecao(s, 4, classification=cls, inspected_by='autor', note='inspecionado')
                self.assertTrue(self.check(5)['ok'], self.check(5)['problems'])
                self.assertFalse(self.check(4)['ok'])

    def test_inconsistent_or_technical_classification_refused(self):
        s = halted_session(self.sessions, 'b', range(1, 4), 4, reason='audit_failed', audit_status='no_feasible')
        for cls in ('timeout', 'primary_out_of_bounds', 'controller_crash'):
            with self.assertRaises(ValueError):
                L.registrar_inspecao(s, 4, classification=cls, inspected_by='autor', note='x')
        with self.assertRaises(ValueError):
            L.registrar_inspecao(s, 4, classification='no_feasible', inspected_by=' ', note='x')
        t = halted_session(self.sessions, 'c', [], 9, reason='attempt_not_completed',
                           provisional='process_failed_inspection_required')
        with self.assertRaises(ValueError):
            L.registrar_inspecao(t, 9, classification='timeout', inspected_by='autor', note='x')

    def test_evidence_changed_after_inspection_blocks(self):
        s = halted_session(self.sessions, 'b', range(1, 4), 4, reason='audit_failed', audit_status='no_feasible')
        L.registrar_inspecao(s, 4, classification='no_feasible', inspected_by='autor', note='x')
        (s / '004_audit.json').write_text(json.dumps({'analysis_row': {'status': 'no_feasible', 'x': 1}}),
                                          encoding='utf-8')
        out = self.check(5)
        self.assertFalse(out['ok'])
        self.assertTrue(any('evidence changed' in p for p in out['problems']))

    def test_secondary_only_outside_is_usable_after_inspection(self):
        s = halted_session(self.sessions, 'b', range(1, 4), 4, reason='audit_failed', audit_status='x')
        good = {'analysis_row': {'status': 'reference_blocked', 'budget_audit': 'verified', 'dual_reference': {
            'arms': {'primary': {'status': 'computed', 'outside_points': 0, 'hv': 0.1},
                     'sensitivity': {'status': 'blocked_outside', 'outside_points': 3}}}}}
        bad = copy.deepcopy(good)
        bad['analysis_row']['dual_reference']['arms']['primary'] = {'status': 'blocked_outside', 'outside_points': 1}
        (s / '004_audit.json').write_text(json.dumps(bad), encoding='utf-8')
        with self.assertRaises(ValueError):
            L.registrar_inspecao(s, 4, classification='secondary_only_outside', inspected_by='autor', note='x')
        (s / '004_audit.json').write_text(json.dumps(good), encoding='utf-8')
        L.registrar_inspecao(s, 4, classification='secondary_only_outside', inspected_by='autor', note='x')
        self.assertTrue(self.check(5)['ok'])

    def test_inspection_is_written_once(self):
        s = halted_session(self.sessions, 'b', range(1, 4), 4, reason='audit_failed', audit_status='no_feasible')
        L.registrar_inspecao(s, 4, classification='no_feasible', inspected_by='autor', note='x')
        with self.assertRaises(FileExistsError):
            L.registrar_inspecao(s, 4, classification='no_feasible', inspected_by='autor', note='y')



if __name__ == '__main__':
    unittest.main()
