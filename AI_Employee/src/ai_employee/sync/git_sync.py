"""Git-based vault synchronization for multi-agent setups.

This module provides GitVaultSync, which handles automatic Git-based
synchronization of the vault between Cloud and Local agents. The vault
is a Git repository, and both agents commit and push/pull changes.

Security rule: Only markdown files and state files sync. Secrets NEVER sync.

Sync flow:
    Cloud Agent writes files → git add → git commit → git push
                                                      ↓
                                              (remote repo)
                                                      ↓
    Local Agent ← git pull → reads files → processes → git add → git commit → git push

Usage:
    >>> from ai_employee.sync.git_sync import GitVaultSync
    >>> sync = GitVaultSync(
    ...     vault_path=Path('/path/to/vault'),
    ...     agent_id='cloud-01',
    ... )
    >>> sync.init_repo()
    >>> sync.sync()  # Commit, pull, push
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import time
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from ai_employee.utils.markdown import generate_frontmatter

if TYPE_CHECKING:
    from pathlib import Path

logger = logging.getLogger(__name__)


# .gitignore content for vault repositories
VAULT_GITIGNORE = """# Secrets — NEVER sync
.env
.env.*
*.key
*.pem
*.p12
tokens/
credentials/
whatsapp_session/

# System files
.internal/
*.lock
*.tmp
.vault_*

# OS files
.DS_Store
Thumbs.db
desktop.ini

# Large files
*.zip
*.tar.gz
*.pdf
*.docx

# Python
__pycache__/
*.pyc
.venv/
"""


class GitVaultSync:
    """Handles Git-based synchronization of the vault between agents.

    The vault is a Git repository. This class manages:
    - Initializing the vault as a Git repo
    - Committing changes automatically
    - Pulling changes from remote
    - Pushing changes to remote
    - Handling merge conflicts

    Attributes:
        vault_path: Path to the vault root (must be a git repo).
        agent_id: Agent identifier for commit messages.
        remote_name: Git remote name (default: 'origin').
        branch: Git branch name (default: 'main').
        sync_interval: Seconds between sync cycles.
        auto_commit: Whether to automatically commit changes.
        _running: Whether the sync loop is active.
    """

    def __init__(
        self,
        vault_path: Path,
        agent_id: str,
        remote_name: str = 'origin',
        branch: str = 'main',
        sync_interval: int = 30,
        auto_commit: bool = True,
    ) -> None:
        """Initialize the GitVaultSync.

        Args:
            vault_path: Path to the vault root directory.
            agent_id: Agent identifier for commit messages.
            remote_name: Git remote name (default: 'origin').
            branch: Git branch name (default: 'main').
            sync_interval: Seconds between sync cycles (default: 30).
            auto_commit: Whether to automatically commit changes (default: True).
        """
        self._vault_path = vault_path.resolve()
        self._agent_id = agent_id
        self._remote_name = remote_name
        self._branch = branch
        self._sync_interval = sync_interval
        self._auto_commit = auto_commit
        self._running = False
        self._logger = logging.getLogger('git_sync')

    @property
    def is_repo(self) -> bool:
        """Check if vault_path is a Git repository.

        Returns:
            True if .git directory exists, False otherwise.
        """
        git_dir = self._vault_path / '.git'
        return git_dir.exists()

    @property
    def has_remote(self) -> bool:
        """Check if a Git remote is configured.

        Returns:
            True if git remote exists, False otherwise.
        """
        if not self.is_repo:
            return False

        try:
            result = self._git_run(['remote'], check=False)
            return bool(result.stdout.strip())
        except Exception:
            return False

    def _git_run(
        self,
        args: list[str],
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        """Run a Git command in the vault directory.

        Args:
            args: Git command arguments (e.g., ['add', '-A']).
            check: If True, raise on non-zero exit.

        Returns:
            CompletedProcess with stdout, stderr, returncode.

        Raises:
            subprocess.CalledProcessError: If check=True and command fails.
            FileNotFoundError: If git is not installed.
        """
        cmd = ['git', *args]
        self._logger.debug('Running: %s', ' '.join(cmd))

        result = subprocess.run(
            cmd,
            cwd=str(self._vault_path),
            capture_output=True,
            text=True,
            check=False,
            env={
                **os.environ,
                'GIT_DIR': str(self._vault_path / '.git'),
                'GIT_WORK_TREE': str(self._vault_path),
            },
        )

        if check and result.returncode != 0:
            self._logger.error(
                'Git command failed: %s\nstderr: %s',
                ' '.join(cmd),
                result.stderr,
            )
            raise subprocess.CalledProcessError(
                result.returncode, cmd, result.stdout, result.stderr
            )

        return result

    def init_repo(self) -> None:
        """Initialize the vault as a Git repository.

        If vault_path is not a git repo, initializes it and creates
        .gitignore. If remote URL is provided via VAULT_GIT_REMOTE env var,
        adds it as origin.

        Does nothing if repo already exists.
        """
        if self.is_repo:
            self._logger.info('Git repo already exists at %s', self._vault_path)
            return

        self._logger.info('Initializing Git repo at %s', self._vault_path)

        # git init
        self._git_run(['init'])

        # Create .gitignore
        gitignore_path = self._vault_path / '.gitignore'
        if not gitignore_path.exists():
            gitignore_path.write_text(VAULT_GITIGNORE, encoding='utf-8')
            self._logger.info('Created .gitignore')

        # Initial commit
        self._git_run(['add', '.gitignore'])
        self._git_run(['commit', '-m', f'Initial vault setup by {self._agent_id}'])
        self._logger.info('Initial commit created')

        # Add remote if VAULT_GIT_REMOTE env var is set
        remote_url = os.environ.get('VAULT_GIT_REMOTE', '')
        if remote_url:
            try:
                self._git_run(['remote', 'add', self._remote_name, remote_url])
                self._logger.info('Added remote: %s', remote_url)
            except subprocess.CalledProcessError as e:
                self._logger.warning('Failed to add remote: %s', e)

    def sync(self) -> dict[str, Any]:
        """Perform a full sync cycle.

        Steps:
        1. Stage all changes: git add -A
        2. Check if changes exist: git diff --cached --quiet
        3. If changes, commit
        4. Pull with rebase: git pull --rebase origin {branch}
        5. Push: git push origin {branch}

        Returns:
            Dict with keys: committed (bool), pushed (bool), pulled (bool),
            conflicts (list[str]).
        """
        result: dict[str, Any] = {
            'committed': False,
            'pushed': False,
            'pulled': False,
            'conflicts': [],
        }

        if not self.is_repo:
            self._logger.warning('Not a git repo, skipping sync')
            return result

        if not self._auto_commit:
            self._logger.debug('Auto-commit disabled, skipping sync')
            return result

        try:
            # 1. Stage all changes
            self._git_run(['add', '-A'])

            # 2. Check if there are changes to commit
            diff_result = self._git_run(['diff', '--cached', '--quiet'], check=False)
            has_changes = diff_result.returncode != 0

            # 3. Commit if changes exist
            if has_changes:
                timestamp = datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')
                self._git_run(['commit', '-m', f'[{self._agent_id}] Auto-sync {timestamp}'])
                result['committed'] = True
                self._logger.info('Committed changes')

            # 4. Pull with rebase (if remote exists)
            if self.has_remote:
                pull_result = self._git_run(
                    ['pull', '--rebase', self._remote_name, self._branch],
                    check=False,
                )

                if pull_result.returncode == 0:
                    result['pulled'] = True
                    self._logger.debug('Pulled changes')
                elif (
                    'conflict' in pull_result.stdout.lower()
                    or 'conflict' in pull_result.stderr.lower()
                ):
                    # Handle rebase conflict
                    self._logger.warning('Rebase conflict detected, aborting and trying merge')
                    self._git_run(['rebase', '--abort'], check=False)

                    # Try merge instead
                    merge_result = self._git_run(
                        ['pull', self._remote_name, self._branch],
                        check=False,
                    )

                    if merge_result.returncode != 0:
                        # Parse conflicted files
                        conflicts = self._parse_conflicts()
                        if conflicts:
                            self._handle_conflict(conflicts)
                            result['conflicts'] = conflicts
                        else:
                            self._logger.error('Merge failed but no conflicts detected')
                    else:
                        result['pulled'] = True
                else:
                    # Non-conflict error (e.g., network)
                    self._logger.warning('Pull failed: %s', pull_result.stderr)

            # 5. Push (if remote exists)
            if self.has_remote:
                push_result = self._git_run(
                    ['push', self._remote_name, self._branch],
                    check=False,
                )

                if push_result.returncode == 0:
                    result['pushed'] = True
                    self._logger.debug('Pushed changes')
                elif 'rejected' in push_result.stderr.lower():
                    # Remote ahead, pull and retry
                    self._logger.info('Push rejected (remote ahead), pulling and retrying')
                    self._git_run(['pull', self._remote_name, self._branch], check=False)
                    retry_result = self._git_run(
                        ['push', self._remote_name, self._branch],
                        check=False,
                    )
                    if retry_result.returncode == 0:
                        result['pushed'] = True
                else:
                    self._logger.warning('Push failed: %s', push_result.stderr)

        except FileNotFoundError:
            self._logger.error('Git not installed, disabling sync')
            self._auto_commit = False
        except Exception as e:
            self._logger.error('Sync error: %s', e)

        return result

    def _parse_conflicts(self) -> list[str]:
        """Parse Git conflict markers to find conflicted files.

        Returns:
            List of conflicted file paths.
        """
        conflicts: list[str] = []
        try:
            result = self._git_run(['diff', '--name-only', '--diff-filter=U'], check=False)
            if result.returncode == 0:
                conflicts = [f.strip() for f in result.stdout.strip().split('\n') if f.strip()]
        except Exception:
            pass
        return conflicts

    def _handle_conflict(self, conflicted_files: list[str]) -> None:
        """Handle merge conflicts by accepting both versions.

        For each conflicted file:
        - Accepts our version as the main file
        - Saves their version as {filename}.conflict
        - Creates an alert in Inbox

        Args:
            conflicted_files: List of conflicted file paths.
        """
        for filepath in conflicted_files:
            file_path = self._vault_path / filepath

            if not file_path.exists():
                continue

            try:
                # Save their version
                their_path = file_path.with_suffix(file_path.suffix + '.conflict')
                self._git_run(['checkout', '--theirs', filepath], check=False)
                if file_path.exists():
                    shutil.copy2(file_path, their_path)

                # Accept our version
                self._git_run(['checkout', '--ours', filepath], check=False)

                # Stage resolved file
                self._git_run(['add', filepath])

                self._logger.info('Resolved conflict: %s', filepath)
            except Exception as e:
                self._logger.error('Failed to resolve conflict for %s: %s', filepath, e)

        # Create conflict alert in Inbox
        self._create_conflict_alert(conflicted_files)

        # Commit resolution
        if conflicted_files:
            self._git_run(['commit', '-m', f'[{self._agent_id}] Resolved conflicts'])

    def _create_conflict_alert(self, conflicted_files: list[str]) -> None:
        """Create an alert file in Inbox for merge conflicts.

        Args:
            conflicted_files: List of conflicted file paths.
        """
        inbox_path = self._vault_path / 'Inbox'
        inbox_path.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now(UTC)
        timestamp_str = timestamp.strftime('%Y%m%dT%H%M%SZ')
        filename = f'ALERT_git_conflict_{timestamp_str}.md'

        metadata: dict[str, Any] = {
            'type': 'system_alert',
            'created': timestamp.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'priority': 'high',
            'source': 'git_sync',
            'agent': self._agent_id,
        }

        file_list = '\n'.join(f'- `{f}`' for f in conflicted_files)
        body = (
            f'# Git Merge Conflict Resolved\n\n'
            f'**Agent:** {self._agent_id}\n'
            f'**Time:** {timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")}\n\n'
            f'## Conflicted Files\n\n{file_list}\n\n'
            f'## Resolution\n\n'
            f'Both versions have been preserved:\n'
            f'- Main file contains our version\n'
            f'- `*.conflict` files contain their version\n\n'
            f'## Action Required\n\n'
            f'- Review the conflict files\n'
            f'- Manually merge if needed\n'
            f'- Delete `.conflict` files when done\n'
        )

        content = generate_frontmatter(metadata, body)
        alert_path = inbox_path / filename
        alert_path.write_text(content, encoding='utf-8')

        self._logger.info('Created conflict alert: %s', filename)

    def run(self) -> None:
        """Run the sync loop.

        Calls sync() every sync_interval seconds. Interruptible sleep
        (same pattern as BaseWatcher). Logs sync results.
        """
        self._running = True
        self._logger.info(
            'GitVaultSync started (interval=%ds, auto_commit=%s)',
            self._sync_interval,
            self._auto_commit,
        )

        try:
            while self._running:
                result = self.sync()

                if result['committed'] or result['pushed'] or result['pulled']:
                    self._logger.info(
                        'Sync: committed=%s, pushed=%s, pulled=%s, conflicts=%d',
                        result['committed'],
                        result['pushed'],
                        result['pulled'],
                        len(result['conflicts']),
                    )

                # Interruptible sleep
                for _ in range(self._sync_interval):
                    if not self._running:
                        break
                    time.sleep(1)
        finally:
            self._logger.info('GitVaultSync stopped')

    def stop(self) -> None:
        """Stop the sync loop.

        Does a final sync before stopping to ensure no pending changes.
        """
        self._logger.info('GitVaultSync stop requested')
        self._running = False

        # Final sync
        if self._auto_commit and self.is_repo:
            self._logger.info('Performing final sync...')
            self.sync()
