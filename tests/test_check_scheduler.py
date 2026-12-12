import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('check_scheduler', ROOT / 'scripts/check_scheduler.py')
check_scheduler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_scheduler)

NOW = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)


def run(created, login='bryancubeles7e9-ai', event='workflow_dispatch'):
    return {'created_at': created, 'event': event, 'triggering_actor': {'login': login}}


class SchedulerCheckTest(unittest.TestCase):
    def test_everything_arriving_is_fine(self):
        problems, relaunch = check_scheduler.assess(NOW, [run('2026-12-12T11:55:00Z')], [run('2026-12-12T07:00:00Z')])
        self.assertEqual((problems, relaunch), ([], False))

    def test_a_silent_cron_job_org_is_noticed_and_the_data_update_relaunched(self):
        problems, relaunch = check_scheduler.assess(NOW, [run('2026-12-12T09:30:00Z')], [run('2026-12-11T13:00:00Z')])
        self.assertEqual(len(problems), 2)
        self.assertIn('vigilancia del robot desde 12/12 09:30 UTC', problems[0])
        self.assertTrue(relaunch)

    def test_runs_started_by_github_itself_do_not_count(self):
        robot = [run('2026-12-12T11:58:00Z', event='schedule'), run('2026-12-12T11:59:00Z', login='github-actions[bot]')]
        problems, _ = check_scheduler.assess(NOW, robot, [run('2026-12-12T07:00:00Z')])
        self.assertIn('desde nunca', problems[0])

    def test_the_health_check_uses_it(self):
        text = (ROOT / '.github/workflows/data-health.yml').read_text(encoding='utf-8')
        self.assertIn('python3 scripts/check_scheduler.py', text)
        self.assertIn('workflows/ufc-events.yml/dispatches', text)
        self.assertIn('tareas programadas', text)


if __name__ == '__main__':
    unittest.main()
