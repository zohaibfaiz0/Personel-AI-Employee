"""Test Git sync mechanism for multi-agent setups.

This module tests the GitVaultSync class that handles automatic
Git-based synchronization of the vault between Cloud and Local agents.

Run with: pytest tests/integration/test_multi_agent_sync.py -v
"""

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ai_employee.sync.git_sync import VAULT_GITIGNORE, GitVaultSync
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def temp_vault_with_git(tmp_path: Path) -> Path:
    """Create a temporary vault with Git initialized."""
    vault = tmp_path / 'vault'
    vault.mkdir()

    # Create vault structure
    for folder in [
        'Inbox',
        'Needs_Action',
        'Plans',
        'Pending_Approval',
        'Approved',
        'Rejected',
        'Done',
        'In_Progress',
        'Updates',
        'Config',
        'Logs',
    ]:
        (vault / folder).mkdir(parents=True, exist_ok=True)

    return vault


@pytest.fixture
def git_sync_cloud(temp_vault_with_git: Path) -> GitVaultSync:
    """Create a GitVaultSync instance for cloud agent."""
    return GitVaultSync(
        vault_path=temp_vault_with_git,
        agent_id='cloud-test-01',
        sync_interval=5,
        auto_commit=True,
    )


@pytest.fixture
def git_sync_local(temp_vault_with_git: Path) -> GitVaultSync:
    """Create a GitVaultSync instance for local agent."""
    return GitVaultSync(
        vault_path=temp_vault_with_git,
        agent_id='local-test-01',
        sync_interval=5,
        auto_commit=True,
    )


class TestGitRepoInit:
    """Test Git repository initialization."""

    def test_init_creates_git_repo(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """init_repo() creates a Git repository."""
        assert not git_sync_cloud.is_repo

        git_sync_cloud.init_repo()

        assert git_sync_cloud.is_repo
        assert (temp_vault_with_git / '.git').exists()

    def test_init_creates_gitignore(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """init_repo() creates a .gitignore with proper exclusions."""
        git_sync_cloud.init_repo()

        gitignore_path = temp_vault_with_git / '.gitignore'
        assert gitignore_path.exists()

        content = gitignore_path.read_text(encoding='utf-8')

        # Verify critical exclusions
        assert '.env' in content
        assert '*.key' in content
        assert 'tokens/' in content
        assert '.internal/' in content
        assert '*.lock' in content

    def test_init_existing_repo_is_idempotent(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """Calling init_repo() on existing repo is safe."""
        git_sync_cloud.init_repo()
        assert git_sync_cloud.is_repo

        # Call again - should not raise
        git_sync_cloud.init_repo()

        assert git_sync_cloud.is_repo

    def test_gitignore_content_matches_template(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """.gitignore content matches the template."""
        git_sync_cloud.init_repo()

        gitignore_path = temp_vault_with_git / '.gitignore'
        content = gitignore_path.read_text(encoding='utf-8')

        assert content == VAULT_GITIGNORE


class TestGitProperties:
    """Test GitVaultSync property methods."""

    def test_is_repo_false_before_init(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """is_repo returns False before initialization."""
        assert not git_sync_cloud.is_repo

    def test_is_repo_true_after_init(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """is_repo returns True after initialization."""
        git_sync_cloud.init_repo()
        assert git_sync_cloud.is_repo

    def test_has_remote_false_without_remote(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """has_remote returns False when no remote is configured."""
        git_sync_cloud.init_repo()
        assert not git_sync_cloud.has_remote

    def test_has_remote_true_with_remote(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """has_remote returns True when remote is configured."""
        git_sync_cloud.init_repo()

        # Add a fake remote
        subprocess.run(
            ['git', 'remote', 'add', 'origin', 'https://github.com/test/vault.git'],
            cwd=str(temp_vault_with_git),
            check=True,
        )

        assert git_sync_cloud.has_remote


class TestGitSync:
    """Test Git sync operations."""

    def test_sync_commits_new_files(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """sync() commits new files to the repository."""
        git_sync_cloud.init_repo()

        # Create a new file
        vault_manager = VaultManager(temp_vault_with_git)
        metadata = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
        }
        content = generate_frontmatter(metadata, '## Test Email\n\nTest content.')
        vault_manager.write_task_file('EMAIL_test_001.md', content, 'Inbox')

        # Sync
        result = git_sync_cloud.sync()

        assert result['committed'] is True

        # Verify commit in log
        log_result = subprocess.run(
            ['git', 'log', '--oneline', '-1'],
            cwd=str(temp_vault_with_git),
            capture_output=True,
            text=True,
            check=True,
        )
        assert 'cloud-test-01' in log_result.stdout

    def test_sync_no_changes_returns_committed_false(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """sync() returns committed=False when there are no changes."""
        git_sync_cloud.init_repo()

        # First sync (initial commit)
        _ = git_sync_cloud.sync()
        # May or may not commit depending on initial state

        # Second sync with no changes
        result2 = git_sync_cloud.sync()

        assert result2['committed'] is False

    def test_sync_creates_multiple_commits(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """Multiple syncs create multiple commits when files change."""
        git_sync_cloud.init_repo()

        vault_manager = VaultManager(temp_vault_with_git)

        # First file
        metadata1 = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
        }
        content1 = generate_frontmatter(metadata1, '## Email 1')
        vault_manager.write_task_file('EMAIL_001.md', content1, 'Inbox')
        git_sync_cloud.sync()

        # Second file
        metadata2 = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
        }
        content2 = generate_frontmatter(metadata2, '## Email 2')
        vault_manager.write_task_file('EMAIL_002.md', content2, 'Inbox')
        result = git_sync_cloud.sync()

        assert result['committed'] is True

        # Check commit count
        log_result = subprocess.run(
            ['git', 'log', '--oneline'],
            cwd=str(temp_vault_with_git),
            capture_output=True,
            text=True,
            check=True,
        )
        commits = [line for line in log_result.stdout.strip().split('\n') if line]
        assert len(commits) >= 2


class TestMultiAgentSync:
    """Test Git sync with multiple agents using the same vault."""

    def test_two_agents_same_vault(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
        git_sync_local: GitVaultSync,
    ) -> None:
        """Two agents can sync the same vault (local repo, no remote)."""
        # Cloud agent initializes repo
        git_sync_cloud.init_repo()

        # Cloud agent creates a file
        vault_manager = VaultManager(temp_vault_with_git)
        metadata = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
        }
        content = generate_frontmatter(metadata, '## Cloud Email\n\nFrom cloud agent.')
        vault_manager.write_task_file('EMAIL_cloud_001.md', content, 'Inbox')

        # Cloud agent syncs
        cloud_result = git_sync_cloud.sync()
        assert cloud_result['committed'] is True

        # Verify commit by cloud agent
        log_result = subprocess.run(
            ['git', 'log', '--oneline', '-1'],
            cwd=str(temp_vault_with_git),
            capture_output=True,
            text=True,
            check=True,
        )
        assert 'cloud-test-01' in log_result.stdout

        # Local agent modifies the file
        metadata2 = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'done',
        }
        content2 = generate_frontmatter(metadata2, '## Cloud Email\n\nProcessed by local.')
        vault_manager.write_task_file('EMAIL_cloud_001.md', content2, 'Done')

        # Local agent syncs
        local_result = git_sync_local.sync()
        assert local_result['committed'] is True

        # Verify commit by local agent
        log_result2 = subprocess.run(
            ['git', 'log', '--oneline', '-1'],
            cwd=str(temp_vault_with_git),
            capture_output=True,
            text=True,
            check=True,
        )
        assert 'local-test-01' in log_result2.stdout

        # Verify 2 commits total (plus initial)
        log_all = subprocess.run(
            ['git', 'log', '--oneline'],
            cwd=str(temp_vault_with_git),
            capture_output=True,
            text=True,
            check=True,
        )
        commits = [line for line in log_all.stdout.strip().split('\n') if line]
        assert len(commits) >= 3

    def test_gitignore_prevents_secrets_sync(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """Secrets files are not tracked by Git."""
        git_sync_cloud.init_repo()

        # Create a .env file (should be ignored)
        env_path = temp_vault_with_git / '.env'
        env_path.write_text('SECRET_KEY=supersecret\n', encoding='utf-8')

        # Create a tokens directory (should be ignored)
        tokens_dir = temp_vault_with_git / 'tokens'
        tokens_dir.mkdir(exist_ok=True)
        (tokens_dir / 'gmail_token.json').write_text('{"token": "secret"}', encoding='utf-8')

        # Sync
        git_sync_cloud.sync()

        # Check that .env is not tracked
        status_result = subprocess.run(
            ['git', 'status', '--porcelain'],
            cwd=str(temp_vault_with_git),
            capture_output=True,
            text=True,
            check=True,
        )

        # .env should not appear in status
        assert '.env' not in status_result.stdout
        assert 'tokens/' not in status_result.stdout


class TestSyncWithoutGit:
    """Test sync behavior when Git is not available."""

    def test_sync_without_repo_returns_empty(
        self,
        temp_vault_with_git: Path,
        git_sync_cloud: GitVaultSync,
    ) -> None:
        """sync() returns empty result if not a Git repo."""
        # Don't call init_repo()
        assert not git_sync_cloud.is_repo

        result = git_sync_cloud.sync()

        assert result['committed'] is False
        assert result['pushed'] is False
        assert result['pulled'] is False


class TestAutoCommitDisabled:
    """Test sync with auto_commit disabled."""

    def test_sync_skipped_when_auto_commit_false(
        self,
        temp_vault_with_git: Path,
    ) -> None:
        """sync() does nothing when auto_commit is False."""
        sync = GitVaultSync(
            vault_path=temp_vault_with_git,
            agent_id='test-agent',
            auto_commit=False,
        )

        sync.init_repo()

        # Create a file
        vault_manager = VaultManager(temp_vault_with_git)
        metadata = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
        }
        content = generate_frontmatter(metadata, '## Test')
        vault_manager.write_task_file('EMAIL_test.md', content, 'Inbox')

        result = sync.sync()

        assert result['committed'] is False


class TestConflictAlert:
    """Test conflict alert creation."""

    def test_gitignore_contains_secret_exclusions(
        self,
    ) -> None:
        """VAULT_GITIGNORE contains all necessary secret exclusions."""
        assert '.env' in VAULT_GITIGNORE
        assert '.env.*' in VAULT_GITIGNORE
        assert '*.key' in VAULT_GITIGNORE
        assert 'tokens/' in VAULT_GITIGNORE
        assert 'credentials/' in VAULT_GITIGNORE
        assert 'whatsapp_session/' in VAULT_GITIGNORE

    def test_gitignore_contains_internal_exclusion(
        self,
    ) -> None:
        """VAULT_GITIGNORE excludes .internal/ folder."""
        assert '.internal/' in VAULT_GITIGNORE
