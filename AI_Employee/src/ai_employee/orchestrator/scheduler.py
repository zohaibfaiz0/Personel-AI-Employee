"""Internal scheduler for recurring tasks.

This module provides a simple scheduler for triggering recurring tasks
without external dependencies. It supports simple interval-based and
day-of-week scheduling.

Schedule Format (schedules.json):
    {
        "schedules": [
            {
                "id": "linkedin-growth-post",
                "enabled": true,
                "schedule": {
                    "type": "weekly",
                    "day": "monday",
                    "hour": 9,
                    "minute": 0
                },
                "task": {
                    "type": "linkedin_post",
                    "description": "Draft LinkedIn post about business growth",
                    "priority": "medium"
                },
                "last_run": null,
                "next_run": "2026-03-02T09:00:00Z"
            }
        ]
    }

Schedule Types:
    - "interval": Every N minutes/hours
    - "daily": Every day at specific time
    - "weekly": Every week on specific day at specific time

Usage:
    >>> from ai_employee.orchestrator.scheduler import Scheduler
    >>>
    >>> scheduler = Scheduler(vault_path)
    >>> scheduler.load_schedules()
    >>> due_tasks = scheduler.check_and_get_due_tasks()
    >>> for task in due_tasks:
    ...     # Create task file in /Inbox
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

logger = logging.getLogger(__name__)

# Days of week mapping
DAYS_OF_WEEK = {
    'monday': 0,
    'tuesday': 1,
    'wednesday': 2,
    'thursday': 3,
    'friday': 4,
    'saturday': 5,
    'sunday': 6,
}


class Schedule:
    """Represents a single scheduled task.

    Attributes:
        id: Unique identifier for this schedule.
        enabled: Whether this schedule is active.
        schedule_type: Type of schedule ('interval', 'daily', 'weekly').
        task: Task payload to create when triggered.
        last_run: When this was last triggered (ISO format or None).
        next_run: When this will next trigger (ISO format or None).
        interval_minutes: For 'interval' type, minutes between runs.
        day: For 'weekly' type, day of week name.
        hour: Hour to run (0-23).
        minute: Minute to run (0-59).
    """

    def __init__(
        self,
        schedule_id: str,
        enabled: bool,
        schedule_config: dict[str, Any],
        task: dict[str, Any],
        last_run: str | None = None,
        next_run: str | None = None,
    ) -> None:
        """Initialize a Schedule from configuration.

        Args:
            schedule_id: Unique identifier.
            enabled: Whether this schedule is active.
            schedule_config: Schedule configuration dict.
            task: Task payload to create when triggered.
            last_run: ISO timestamp of last run.
            next_run: ISO timestamp of next run.
        """
        self.id = schedule_id
        self.enabled = enabled
        self.schedule_type = schedule_config.get('type', 'interval')
        self.task = task
        self.last_run = last_run
        self._next_run: datetime | None = None

        # Parse schedule config
        self.interval_minutes: int | None = None
        self.day: str | None = None
        self.hour: int = 0
        self.minute: int = 0

        if self.schedule_type == 'interval':
            interval = schedule_config.get('interval', 60)
            unit = schedule_config.get('unit', 'minutes')
            if unit == 'hours':
                self.interval_minutes = interval * 60
            elif unit == 'days':
                self.interval_minutes = interval * 60 * 24
            else:
                self.interval_minutes = interval

        elif self.schedule_type == 'daily':
            self.hour = schedule_config.get('hour', 9)
            self.minute = schedule_config.get('minute', 0)

        elif self.schedule_type == 'weekly':
            self.day = schedule_config.get('day', 'monday').lower()
            self.hour = schedule_config.get('hour', 9)
            self.minute = schedule_config.get('minute', 0)

        # Parse or compute next_run
        if next_run:
            try:
                self._next_run = datetime.fromisoformat(next_run.replace('Z', '+00:00'))
            except ValueError:
                self._next_run = self._compute_next_run()
        else:
            self._next_run = self._compute_next_run()

    @property
    def next_run(self) -> datetime | None:
        """Get the next run time.

        Returns:
            Next run datetime or None.
        """
        return self._next_run

    def _compute_next_run(self) -> datetime:
        """Compute the next run time based on schedule config.

        Returns:
            Computed next run datetime in UTC.
        """
        now = datetime.now(UTC)

        if self.schedule_type == 'interval':
            if self.last_run:
                last = datetime.fromisoformat(self.last_run.replace('Z', '+00:00'))
                return last + timedelta(minutes=self.interval_minutes or 60)
            return now + timedelta(minutes=self.interval_minutes or 60)

        elif self.schedule_type == 'daily':
            # Next occurrence of hour:minute today or tomorrow
            target = now.replace(hour=self.hour, minute=self.minute, second=0, microsecond=0)
            if target <= now:
                target += timedelta(days=1)
            return target

        elif self.schedule_type == 'weekly':
            # Next occurrence of day:hour:minute
            target_day = DAYS_OF_WEEK.get(self.day or 'monday', 0)
            current_day = now.weekday()

            # Calculate days until target day
            days_ahead = target_day - current_day
            if days_ahead < 0:
                days_ahead += 7
            elif days_ahead == 0:
                # Same day - check if time has passed
                target_time = now.replace(
                    hour=self.hour, minute=self.minute, second=0, microsecond=0
                )
                if target_time <= now:
                    days_ahead = 7  # Next week

            target = now.replace(hour=self.hour, minute=self.minute, second=0, microsecond=0)
            target += timedelta(days=days_ahead)
            return target

        # Default: 1 hour from now
        return now + timedelta(hours=1)

    def is_due(self, now: datetime | None = None) -> bool:
        """Check if this schedule is due to run.

        Args:
            now: Current time (defaults to UTC now).

        Returns:
            True if the schedule should run now.
        """
        if not self.enabled:
            return False

        if now is None:
            now = datetime.now(UTC)

        if self._next_run is None:
            return False

        return now >= self._next_run

    def mark_run(self, run_time: datetime | None = None) -> None:
        """Mark this schedule as having run.

        Updates last_run and computes next_run.

        Args:
            run_time: When the run occurred (defaults to now).
        """
        if run_time is None:
            run_time = datetime.now(UTC)

        self.last_run = run_time.strftime('%Y-%m-%dT%H:%M:%SZ')
        self._next_run = self._compute_next_run()

        logger.debug(
            'Schedule %s marked run at %s, next run: %s',
            self.id,
            self.last_run,
            self._next_run.strftime('%Y-%m-%dT%H:%M:%SZ') if self._next_run else 'None',
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert this schedule to a dictionary for serialization.

        Returns:
            Dictionary representation.
        """
        schedule_config: dict[str, Any] = {'type': self.schedule_type}

        if self.schedule_type == 'interval':
            schedule_config['interval'] = self.interval_minutes
            schedule_config['unit'] = 'minutes'
        elif self.schedule_type == 'daily':
            schedule_config['hour'] = self.hour
            schedule_config['minute'] = self.minute
        elif self.schedule_type == 'weekly':
            schedule_config['day'] = self.day
            schedule_config['hour'] = self.hour
            schedule_config['minute'] = self.minute

        return {
            'id': self.id,
            'enabled': self.enabled,
            'schedule': schedule_config,
            'task': self.task,
            'last_run': self.last_run,
            'next_run': self._next_run.strftime('%Y-%m-%dT%H:%M:%SZ') if self._next_run else None,
        }


class Scheduler:
    """Manages scheduled tasks for the AI Employee.

    Loads schedules from Config/schedules.json, checks for due tasks,
    and creates task files when schedules trigger.

    Attributes:
        _vault_path: Path to the vault root.
        _schedules_path: Path to schedules.json.
        _schedules: List of Schedule objects.
    """

    def __init__(self, vault_path: Path) -> None:
        """Initialize the Scheduler.

        Args:
            vault_path: Path to the vault root directory.
        """
        self._vault_path = vault_path
        self._schedules_path = vault_path / 'Config' / 'schedules.json'
        self._schedules: list[Schedule] = []
        self._logger = logging.getLogger('scheduler')

    def load_schedules(self) -> int:
        """Load schedules from the JSON file.

        Creates default schedules file if it doesn't exist.

        Returns:
            Number of schedules loaded.
        """
        if not self._schedules_path.exists():
            self._logger.info('No schedules file found, creating default')
            self._create_default_schedules()
            # Now load the newly created defaults
            return self.load_schedules()

        try:
            with self._schedules_path.open('r', encoding='utf-8') as f:
                data = json.load(f)

            schedules_data = data.get('schedules', [])
            self._schedules = [
                Schedule(
                    schedule_id=s['id'],
                    enabled=s.get('enabled', True),
                    schedule_config=s.get('schedule', {}),
                    task=s.get('task', {}),
                    last_run=s.get('last_run'),
                    next_run=s.get('next_run'),
                )
                for s in schedules_data
            ]

            self._logger.info('Loaded %d schedule(s)', len(self._schedules))
            return len(self._schedules)

        except (json.JSONDecodeError, KeyError) as e:
            self._logger.error('Failed to load schedules: %s', e)
            self._schedules = []
            return 0

    def _create_default_schedules(self) -> None:
        """Create the default schedules.json file."""
        self._schedules_path.parent.mkdir(parents=True, exist_ok=True)

        default_data = {
            'schedules': [
                {
                    'id': 'weekly-ceo-briefing',
                    'enabled': True,
                    'schedule': {
                        'type': 'weekly',
                        'day': 'monday',
                        'hour': 9,
                        'minute': 0,
                    },
                    'task': {
                        'type': 'ceo_briefing',
                        'description': 'Generate weekly CEO briefing with system health and financial summary',
                        'priority': 'high',
                        'period': 'week',
                    },
                    'last_run': None,
                    'next_run': None,
                },
                {
                    'id': 'linkedin-growth-post',
                    'enabled': True,
                    'schedule': {
                        'type': 'weekly',
                        'day': 'monday',
                        'hour': 10,
                        'minute': 0,
                    },
                    'task': {
                        'type': 'linkedin_post',
                        'description': 'Draft LinkedIn post about business growth',
                        'priority': 'medium',
                        'template': (
                            'Share an insight about business growth, '
                            'entrepreneurship, or lessons learned. '
                            'Keep it authentic and valuable.'
                        ),
                    },
                    'last_run': None,
                    'next_run': None,
                },
                {
                    'id': 'twitter-weekly-post',
                    'enabled': True,
                    'schedule': {
                        'type': 'weekly',
                        'day': 'wednesday',
                        'hour': 11,
                        'minute': 0,
                    },
                    'task': {
                        'type': 'twitter_post',
                        'description': 'Generate and post weekly tweet about business',
                        'priority': 'medium',
                        'template': (
                            'Share a quick tip, insight, or update. Keep it concise and engaging.'
                        ),
                    },
                    'last_run': None,
                    'next_run': None,
                },
                {
                    'id': 'weekly-accounting-audit',
                    'enabled': True,
                    'schedule': {
                        'type': 'weekly',
                        'day': 'monday',
                        'hour': 8,
                        'minute': 0,
                    },
                    'task': {
                        'type': 'accounting_audit',
                        'description': 'Review weekly accounting entries and generate summary',
                        'priority': 'high',
                    },
                    'last_run': None,
                    'next_run': None,
                },
            ],
        }

        with self._schedules_path.open('w', encoding='utf-8') as f:
            json.dump(default_data, f, indent=2)

        self._logger.info('Created default schedules.json')

    def save_schedules(self) -> None:
        """Save current schedules to the JSON file."""
        self._schedules_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            'schedules': [s.to_dict() for s in self._schedules],
        }

        with self._schedules_path.open('w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

        self._logger.debug('Saved %d schedule(s)', len(self._schedules))

    def check_and_get_due_tasks(self) -> list[dict[str, Any]]:
        """Check for due schedules and return their task payloads.

        Marks due schedules as run and updates next_run times.
        Call save_schedules() after to persist changes.

        Returns:
            List of task payloads for due schedules.
        """
        now = datetime.now(UTC)
        due_tasks: list[dict[str, Any]] = []

        for schedule in self._schedules:
            if schedule.is_due(now):
                self._logger.info('Schedule due: %s', schedule.id)

                # Create task payload with schedule metadata
                task_payload = {
                    **schedule.task,
                    '_schedule_id': schedule.id,
                    '_triggered_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
                }
                due_tasks.append(task_payload)

                # Mark as run
                schedule.mark_run(now)

        if due_tasks:
            self.save_schedules()

        return due_tasks

    def schedule_task(
        self,
        schedule_id: str,
        schedule_config: dict[str, Any],
        task: dict[str, Any],
        enabled: bool = True,
    ) -> Schedule:
        """Add or update a scheduled task.

        Args:
            schedule_id: Unique identifier for this schedule.
            schedule_config: Schedule configuration (type, day, hour, etc.).
            task: Task payload to create when triggered.
            enabled: Whether this schedule is active.

        Returns:
            The created or updated Schedule object.
        """
        # Check if schedule with this ID already exists
        existing = next((s for s in self._schedules if s.id == schedule_id), None)

        if existing:
            # Update existing schedule
            self._schedules.remove(existing)

        new_schedule = Schedule(
            schedule_id=schedule_id,
            enabled=enabled,
            schedule_config=schedule_config,
            task=task,
        )
        self._schedules.append(new_schedule)
        self.save_schedules()

        self._logger.info('Scheduled task: %s', schedule_id)
        return new_schedule

    def remove_schedule(self, schedule_id: str) -> bool:
        """Remove a scheduled task.

        Args:
            schedule_id: ID of the schedule to remove.

        Returns:
            True if removed, False if not found.
        """
        for i, schedule in enumerate(self._schedules):
            if schedule.id == schedule_id:
                self._schedules.pop(i)
                self.save_schedules()
                self._logger.info('Removed schedule: %s', schedule_id)
                return True

        return False

    def get_schedules(self) -> list[Schedule]:
        """Get all schedules.

        Returns:
            List of Schedule objects.
        """
        return self._schedules.copy()

    def get_schedule(self, schedule_id: str) -> Schedule | None:
        """Get a specific schedule by ID.

        Args:
            schedule_id: The schedule ID to find.

        Returns:
            Schedule object or None if not found.
        """
        return next((s for s in self._schedules if s.id == schedule_id), None)


def get_default_schedules_json() -> str:
    """Get the default schedules JSON content.

    Used by setup_vault.py to create the initial schedules file.

    Returns:
        JSON string of default schedules.
    """
    default_schedules = {
        'schedules': [
            {
                'id': 'weekly-accounting-audit',
                'enabled': True,
                'schedule': {
                    'type': 'weekly',
                    'day': 'monday',
                    'hour': 8,
                    'minute': 0,
                },
                'task': {
                    'type': 'accounting_audit',
                    'description': 'Review weekly accounting entries and generate summary',
                    'priority': 'high',
                },
                'last_run': None,
                'next_run': None,
            },
            {
                'id': 'linkedin-weekly-post',
                'enabled': True,
                'schedule': {
                    'type': 'weekly',
                    'day': 'tuesday',
                    'hour': 10,
                    'minute': 0,
                },
                'task': {
                    'type': 'linkedin_post',
                    'description': 'Draft LinkedIn post about business growth',
                    'priority': 'medium',
                    'template': (
                        'Share an insight about business growth, '
                        'entrepreneurship, or lessons learned. '
                        'Keep it authentic and valuable.'
                    ),
                },
                'last_run': None,
                'next_run': None,
            },
            {
                'id': 'twitter-weekly-post',
                'enabled': True,
                'schedule': {
                    'type': 'weekly',
                    'day': 'wednesday',
                    'hour': 11,
                    'minute': 0,
                },
                'task': {
                    'type': 'twitter_post',
                    'description': 'Draft Twitter/X post',
                    'priority': 'medium',
                    'template': (
                        'Share a quick tip, insight, or engaging question. '
                        'Keep it under 280 characters. '
                        'Make it shareable and conversational.'
                    ),
                },
                'last_run': None,
                'next_run': None,
            },
            {
                'id': 'facebook-weekly-post',
                'enabled': True,
                'schedule': {
                    'type': 'weekly',
                    'day': 'thursday',
                    'hour': 10,
                    'minute': 0,
                },
                'task': {
                    'type': 'facebook_post',
                    'description': 'Draft Facebook page post',
                    'priority': 'medium',
                    'template': (
                        'Share an engaging update about business activities, '
                        'company news, or industry insights. '
                        'Include an image suggestion for better engagement.'
                    ),
                },
                'last_run': None,
                'next_run': None,
            },
            {
                'id': 'instagram-weekly-post',
                'enabled': True,
                'schedule': {
                    'type': 'weekly',
                    'day': 'friday',
                    'hour': 11,
                    'minute': 0,
                },
                'task': {
                    'type': 'instagram_post',
                    'description': 'Draft Instagram post',
                    'priority': 'medium',
                    'template': (
                        'Create an engaging Instagram caption with relevant hashtags. '
                        'Focus on visual storytelling and brand personality. '
                        'Include an image suggestion that would complement the caption.'
                    ),
                },
                'last_run': None,
                'next_run': None,
            },
        ],
    }
    return json.dumps(default_schedules, indent=2)
