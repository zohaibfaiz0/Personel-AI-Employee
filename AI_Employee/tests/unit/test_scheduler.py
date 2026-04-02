"""Tests for the scheduler module.

Tests cover:
- Schedule creation and parsing
- Interval, daily, and weekly schedule types
- Due time calculation
- Task scheduling and retrieval
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ai_employee.orchestrator.scheduler import (
    DAYS_OF_WEEK,
    Schedule,
    Scheduler,
    get_default_schedules_json,
)


class TestScheduleInit:
    """Tests for Schedule initialization."""

    def test_creates_interval_schedule(self) -> None:
        """Test creating an interval schedule."""
        schedule = Schedule(
            schedule_id='test-interval',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 30, 'unit': 'minutes'},
            task={'type': 'test'},
        )

        assert schedule.id == 'test-interval'
        assert schedule.enabled is True
        assert schedule.schedule_type == 'interval'
        assert schedule.interval_minutes == 30

    def test_creates_interval_schedule_in_hours(self) -> None:
        """Test creating an interval schedule in hours."""
        schedule = Schedule(
            schedule_id='test-hours',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 2, 'unit': 'hours'},
            task={'type': 'test'},
        )

        assert schedule.interval_minutes == 120  # 2 hours = 120 minutes

    def test_creates_daily_schedule(self) -> None:
        """Test creating a daily schedule."""
        schedule = Schedule(
            schedule_id='test-daily',
            enabled=True,
            schedule_config={'type': 'daily', 'hour': 9, 'minute': 30},
            task={'type': 'test'},
        )

        assert schedule.schedule_type == 'daily'
        assert schedule.hour == 9
        assert schedule.minute == 30

    def test_creates_weekly_schedule(self) -> None:
        """Test creating a weekly schedule."""
        schedule = Schedule(
            schedule_id='test-weekly',
            enabled=True,
            schedule_config={'type': 'weekly', 'day': 'monday', 'hour': 9, 'minute': 0},
            task={'type': 'test'},
        )

        assert schedule.schedule_type == 'weekly'
        assert schedule.day == 'monday'
        assert schedule.hour == 9

    def test_creates_schedule_with_existing_next_run(self) -> None:
        """Test creating a schedule with pre-computed next_run."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test'},
            next_run='2026-03-02T09:00:00Z',
        )

        assert schedule.next_run is not None
        assert schedule.next_run.year == 2026


class TestScheduleIsDue:
    """Tests for Schedule.is_due()."""

    def test_returns_false_when_disabled(self) -> None:
        """Test disabled schedule is never due."""
        schedule = Schedule(
            schedule_id='disabled',
            enabled=False,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test'},
        )

        # Even if next_run is in the past
        schedule._next_run = datetime.now(UTC) - timedelta(hours=1)

        assert schedule.is_due() is False

    def test_returns_true_when_next_run_is_past(self) -> None:
        """Test schedule is due when next_run is in the past."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test'},
        )

        # Set next_run to 1 hour ago
        schedule._next_run = datetime.now(UTC) - timedelta(hours=1)

        assert schedule.is_due() is True

    def test_returns_false_when_next_run_is_future(self) -> None:
        """Test schedule is not due when next_run is in the future."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test'},
        )

        # Set next_run to 1 hour from now
        schedule._next_run = datetime.now(UTC) + timedelta(hours=1)

        assert schedule.is_due() is False


class TestScheduleComputeNextRun:
    """Tests for Schedule._compute_next_run()."""

    def test_computes_interval_next_run(self) -> None:
        """Test next run computation for interval schedule."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 30},
            task={'type': 'test'},
        )

        next_run = schedule._compute_next_run()
        now = datetime.now(UTC)

        # Should be approximately 30 minutes from now
        delta = next_run - now
        assert 29 * 60 <= delta.total_seconds() <= 31 * 60

    def test_computes_daily_next_run(self) -> None:
        """Test next run computation for daily schedule."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'daily', 'hour': 9, 'minute': 0},
            task={'type': 'test'},
        )

        next_run = schedule._compute_next_run()

        # Should be today 9am or tomorrow 9am
        assert next_run.hour == 9
        assert next_run.minute == 0

    def test_computes_weekly_next_run(self) -> None:
        """Test next run computation for weekly schedule."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'weekly', 'day': 'monday', 'hour': 9, 'minute': 0},
            task={'type': 'test'},
        )

        next_run = schedule._compute_next_run()

        # Should be a Monday at 9am
        assert next_run.weekday() == DAYS_OF_WEEK['monday']
        assert next_run.hour == 9


class TestScheduleMarkRun:
    """Tests for Schedule.mark_run()."""

    def test_updates_last_run(self) -> None:
        """Test that mark_run updates last_run."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test'},
        )

        run_time = datetime.now(UTC)
        schedule.mark_run(run_time)

        assert schedule.last_run is not None
        assert run_time.strftime('%Y-%m-%dT%H:%M:%SZ') in schedule.last_run

    def test_updates_next_run(self) -> None:
        """Test that mark_run computes new next_run."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test'},
        )

        old_next_run = schedule.next_run
        schedule.mark_run()

        # next_run should be updated
        assert schedule.next_run != old_next_run


class TestScheduleToDict:
    """Tests for Schedule.to_dict()."""

    def test_serializes_to_dict(self) -> None:
        """Test schedule serializes correctly."""
        schedule = Schedule(
            schedule_id='test',
            enabled=True,
            schedule_config={'type': 'weekly', 'day': 'monday', 'hour': 9, 'minute': 0},
            task={'type': 'test_task', 'priority': 'high'},
        )

        data = schedule.to_dict()

        assert data['id'] == 'test'
        assert data['enabled'] is True
        assert data['schedule']['type'] == 'weekly'
        assert data['schedule']['day'] == 'monday'
        assert data['task']['type'] == 'test_task'


class TestSchedulerInit:
    """Tests for Scheduler initialization."""

    def test_initializes_with_vault_path(self, tmp_path: Path) -> None:
        """Test scheduler initializes with vault path."""
        scheduler = Scheduler(tmp_path)

        assert scheduler._vault_path == tmp_path
        assert scheduler._schedules_path == tmp_path / 'Config' / 'schedules.json'


class TestSchedulerLoadSchedules:
    """Tests for Scheduler.load_schedules()."""

    def test_creates_default_when_missing(self, tmp_path: Path) -> None:
        """Test creates default schedules.json if missing."""
        scheduler = Scheduler(tmp_path)
        count = scheduler.load_schedules()

        # Should create default and return 0 (no existing schedules)
        assert count == 1  # Default has 1 schedule
        assert scheduler._schedules_path.exists()

    def test_loads_existing_schedules(self, tmp_path: Path) -> None:
        """Test loads existing schedules from file."""
        # Create schedules file
        config_dir = tmp_path / 'Config'
        config_dir.mkdir(parents=True)
        schedules_file = config_dir / 'schedules.json'
        schedules_file.write_text(
            json.dumps(
                {
                    'schedules': [
                        {
                            'id': 'test-schedule',
                            'enabled': True,
                            'schedule': {'type': 'interval', 'interval': 60},
                            'task': {'type': 'test'},
                            'last_run': None,
                            'next_run': None,
                        },
                    ],
                }
            )
        )

        scheduler = Scheduler(tmp_path)
        count = scheduler.load_schedules()

        assert count == 1
        assert len(scheduler._schedules) == 1
        assert scheduler._schedules[0].id == 'test-schedule'

    def test_handles_invalid_json(self, tmp_path: Path) -> None:
        """Test handles invalid JSON gracefully."""
        config_dir = tmp_path / 'Config'
        config_dir.mkdir(parents=True)
        schedules_file = config_dir / 'schedules.json'
        schedules_file.write_text('not valid json')

        scheduler = Scheduler(tmp_path)
        count = scheduler.load_schedules()

        # Should return 0 and have empty schedules
        assert count == 0
        assert scheduler._schedules == []


class TestSchedulerCheckAndGetDueTasks:
    """Tests for Scheduler.check_and_get_due_tasks()."""

    def test_returns_empty_when_no_due_tasks(self, tmp_path: Path) -> None:
        """Test returns empty list when no tasks are due."""
        scheduler = Scheduler(tmp_path)
        scheduler.load_schedules()

        # Set all schedules to future
        for schedule in scheduler._schedules:
            schedule._next_run = datetime.now(UTC) + timedelta(hours=1)

        due_tasks = scheduler.check_and_get_due_tasks()

        assert due_tasks == []

    def test_returns_due_task_payloads(self, tmp_path: Path) -> None:
        """Test returns task payloads for due schedules."""
        scheduler = Scheduler(tmp_path)
        scheduler.load_schedules()

        # Set first schedule to be due now
        scheduler._schedules[0]._next_run = datetime.now(UTC) - timedelta(minutes=1)

        due_tasks = scheduler.check_and_get_due_tasks()

        assert len(due_tasks) == 1
        assert '_schedule_id' in due_tasks[0]
        assert '_triggered_at' in due_tasks[0]


class TestSchedulerScheduleTask:
    """Tests for Scheduler.schedule_task()."""

    def test_adds_new_schedule(self, tmp_path: Path) -> None:
        """Test adding a new schedule."""
        scheduler = Scheduler(tmp_path)
        scheduler.load_schedules()
        initial_count = len(scheduler._schedules)

        schedule = scheduler.schedule_task(
            schedule_id='new-task',
            schedule_config={'type': 'interval', 'interval': 30},
            task={'type': 'new_task'},
        )

        assert len(scheduler._schedules) == initial_count + 1
        assert schedule.id == 'new-task'

    def test_updates_existing_schedule(self, tmp_path: Path) -> None:
        """Test updating an existing schedule."""
        scheduler = Scheduler(tmp_path)
        scheduler.load_schedules()

        # Add initial schedule
        scheduler.schedule_task(
            schedule_id='test-task',
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'original'},
        )

        # Update it
        schedule = scheduler.schedule_task(
            schedule_id='test-task',
            schedule_config={'type': 'interval', 'interval': 30},
            task={'type': 'updated'},
        )

        # Should still have only one schedule with this id
        assert len([s for s in scheduler._schedules if s.id == 'test-task']) == 1
        assert schedule.task['type'] == 'updated'


class TestSchedulerRemoveSchedule:
    """Tests for Scheduler.remove_schedule()."""

    def test_removes_existing_schedule(self, tmp_path: Path) -> None:
        """Test removing an existing schedule."""
        scheduler = Scheduler(tmp_path)
        scheduler.load_schedules()

        # Add a schedule
        scheduler.schedule_task(
            schedule_id='to-remove',
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test'},
        )

        result = scheduler.remove_schedule('to-remove')

        assert result is True
        assert scheduler.get_schedule('to-remove') is None

    def test_returns_false_for_nonexistent(self, tmp_path: Path) -> None:
        """Test returns False for nonexistent schedule."""
        scheduler = Scheduler(tmp_path)
        scheduler.load_schedules()

        result = scheduler.remove_schedule('nonexistent')

        assert result is False


class TestGetDefaultSchedulesJson:
    """Tests for get_default_schedules_json()."""

    def test_returns_valid_json(self) -> None:
        """Test returns valid JSON string."""
        json_str = get_default_schedules_json()
        data = json.loads(json_str)

        assert 'schedules' in data
        assert len(data['schedules']) >= 1

    def test_contains_linkedin_schedule(self) -> None:
        """Test contains the default LinkedIn schedule."""
        json_str = get_default_schedules_json()
        data = json.loads(json_str)

        schedule_ids = [s['id'] for s in data['schedules']]
        assert 'linkedin-growth-post' in schedule_ids

    def test_linkedin_schedule_is_weekly_monday(self) -> None:
        """Test LinkedIn schedule is weekly on Monday at 9am."""
        json_str = get_default_schedules_json()
        data = json.loads(json_str)

        linkedin_schedule = next(s for s in data['schedules'] if s['id'] == 'linkedin-growth-post')

        assert linkedin_schedule['schedule']['type'] == 'weekly'
        assert linkedin_schedule['schedule']['day'] == 'monday'
        assert linkedin_schedule['schedule']['hour'] == 9
