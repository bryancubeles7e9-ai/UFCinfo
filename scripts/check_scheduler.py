#!/usr/bin/env python3
"""Is cron-job.org still starting the scheduled tasks?

cron-job.org starts the robot watch every 5 minutes and the data update at 08:00 and 14:00 (Madrid) with a GitHub
key. If that key expires or cron-job.org stops, nothing fails visibly: the runs simply stop arriving. GitHub's own
schedule (which starts this check now and then) is the fallback that notices it.

Writes to $GITHUB_OUTPUT:
  problem=<text>   empty when everything arrives
  relaunch=true    when the data update is overdue and a substitute run should start now
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ROBOT_LIMIT = timedelta(hours=2)     # Started every 5 minutes: two hours without one means it stopped.
EVENTS_LIMIT = timedelta(hours=20)   # Started at 08:00 and 14:00: the longest normal gap is 18 hours.


def _time(text):
    return datetime.fromisoformat(text.replace('Z', '+00:00'))


def last_started_by_a_person_or_key(runs):
    """Newest run started through the API with a key (cron-job.org) or by hand; GitHub's own runs do not count."""
    times = [_time(run['created_at']) for run in runs
             if run.get('event') == 'workflow_dispatch'
             and not ((run.get('triggering_actor') or {}).get('login') or '').endswith('[bot]')]
    return max(times, default=None)


def assess(now, robot_runs, events_runs):
    problems, relaunch = [], False
    robot = last_started_by_a_person_or_key(robot_runs)
    if robot is None or now - robot > ROBOT_LIMIT:
        since = robot.strftime('%d/%m %H:%M UTC') if robot else 'nunca'
        problems.append(f'cron-job.org no lanza la vigilancia del robot desde {since}.')
    events = last_started_by_a_person_or_key(events_runs)
    if events is None or now - events > EVENTS_LIMIT:
        since = events.strftime('%d/%m %H:%M UTC') if events else 'nunca'
        problems.append(f'cron-job.org no lanza la actualización de datos desde {since}; se lanza una ahora.')
        relaunch = True
    return problems, relaunch


def runs(workflow):
    repo, token = os.environ['GITHUB_REPOSITORY'], os.environ['GITHUB_TOKEN']
    request = urllib.request.Request(
        f'https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs?event=workflow_dispatch&per_page=30',
        headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer).get('workflow_runs') or []


def main():
    problems, relaunch = assess(datetime.now(timezone.utc), runs('robot-watch.yml'), runs('ufc-events.yml'))
    print('\n'.join(problems) if problems else 'cron-job.org lanza las tareas con normalidad.')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        output.write(f"problem={' '.join(problems)}\n")
        output.write(f"relaunch={'true' if relaunch else 'false'}\n")
    return 0


if __name__ == '__main__':
    sys.exit(main())
