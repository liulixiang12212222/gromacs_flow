"""Tests for Python actions executed through the shared plan."""
import tempfile
import unittest
from pathlib import Path
from mdflow.plan import Plan, PlanStep
from mdflow.commands import CommandRunner

class ActionPlanTests(unittest.TestCase):
    def test_action_failure_stops_following_steps(self):
        seen = []
        plan = Plan([PlanStep('failure', None, action=lambda: False),
                     PlanStep('later', None, action=lambda: seen.append('later'))])
        with self.assertRaisesRegex(RuntimeError, 'failure'):
            plan.run(CommandRunner())
        self.assertEqual(seen, [])

    def test_success_marker_and_disabled_action(self):
        with tempfile.TemporaryDirectory() as temp:
            seen = []
            plan = Plan([PlanStep('disabled', None, enabled=False, action=lambda: seen.append('disabled')),
                         PlanStep('work', None, marker='done', action=lambda: seen.append('work'))])
            plan.run(CommandRunner(), cwd=temp)
            plan.run(CommandRunner(), cwd=temp)
            self.assertEqual(seen, ['work'])
            self.assertTrue((Path(temp)/'done').exists())
            plan.run(CommandRunner(), cwd=temp, force_rerun=True)
            self.assertEqual(seen, ['work', 'work'])

    def test_dry_run_never_invokes_action(self):
        seen = []
        plan = Plan([PlanStep('work', None, action=lambda: seen.append('work'))])
        plan.run(CommandRunner(dry_run=True))
        self.assertEqual(seen, [])
        self.assertTrue(plan.to_dict()['steps'][0]['executable'])

if __name__ == '__main__': unittest.main()
