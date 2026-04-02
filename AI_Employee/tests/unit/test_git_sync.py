"""Tests for GitVaultSync.

Tests Git-based vault synchronization without actual Git remote
(local repo only). Tests commit logic only, not push/pull.

These tests require git to be installed and available in PATH.
"""

import subprocess
from pathlib import Path

import pytest

from ai_employee.sync.git_sync import VAULT_GITIGNORE, GitVaultSync


@pytest.fixture
def temp_vault(tmp_path: Path) -> Path:
    """Create a temporary vault directory."""
    vault = tmp_path / 'vault'
    vault.mkdir()
    return vault


@pytest.fixture
def git_sync(temp_vault: Path) -> GitVaultSync:
    """Create a GitVaultSync instance."""
    return GitVaultSync(
        vault_path=temp_vault,
        agent_id='test-agent-01',
        sync_interval=30,
    )


def git_available() -> bool:
    """Check if git is available in PATH."""
    try:
        subprocess.run(['git', '--version'], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


@pytest.mark.skipif(not git_available(), reason='git not installed')
class TestGitVaultSyncInit:
    """Tests for GitVaultSync initialization."""

    def test_init_repo_creates_git_directory(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """init_repo should create .git directory."""
        assert not (temp_vault / '.git').exists()

        git_sync.init_repo()

        assert (temp_vault / '.git').exists()
        assert (temp_vault / '.git').is_dir()

    def test_init_repo_creates_gitignore(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """init_repo should create .gitignore with correct content."""
        git_sync.init_repo()

        gitignore_path = temp_vault / '.gitignore'
        assert gitignore_path.exists()

        content = gitignore_path.read_text(encoding='utf-8')
        assert '.env' in content
        assert '*.key' in content
        assert '__pycache__/' in content

    def test_init_repo_is_idempotent(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """Calling init_repo twice should not error."""
        git_sync.init_repo()
        git_sync.init_repo()  # Second call should be safe

        assert (temp_vault / '.git').exists()

    def test_init_repo_creates_initial_commit(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """init_repo should create initial commit."""
        git_sync.init_repo()

        # Check git log
        result = subprocess.run(
            ['git', 'log', '--oneline'],
            cwd=str(temp_vault),
            capture_output=True,
            text=True,
            check=True,
        )

        assert 'Initial vault setup' in result.stdout


@pytest.mark.skipif(not git_available(), reason='git not installed')
class TestGitVaultSyncProperties:
    """Tests for is_repo and has_remote properties."""

    def test_is_repo_false_before_init(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """is_repo should return False before init."""
        assert git_sync.is_repo is False

    def test_is_repo_true_after_init(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """is_repo should return True after init."""
        git_sync.init_repo()
        assert git_sync.is_repo is True

    def test_has_remote_false_when_no_remote(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """has_remote should return False when no remote configured."""
        git_sync.init_repo()
        assert git_sync.has_remote is False

    def test_has_remote_true_when_remote_exists(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """has_remote should return True when remote is configured."""
        git_sync.init_repo()

        # Add a fake remote
        subprocess.run(
            ['git', 'remote', 'add', 'origin', 'https://github.com/fake/repo.git'],
            cwd=str(temp_vault),
            capture_output=True,
            check=True,
        )

        assert git_sync.has_remote is True


@pytest.mark.skipif(not git_available(), reason='git not installed')
class TestGitVaultSyncSync:
    """Tests for sync() method."""

    def test_sync_commits_changes(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """sync should commit new files."""
        git_sync.init_repo()

        # Create a new file
        test_file = temp_vault / 'test.md'
        test_file.write_text('# Test\n', encoding='utf-8')

        result = git_sync.sync()

        assert result['committed'] is True

        # Verify file is committed
        log_result = subprocess.run(
            ['git', 'log', '--oneline', '-1'],
            cwd=str(temp_vault),
            capture_output=True,
            text=True,
            check=True,
        )
        assert 'Auto-sync' in log_result.stdout

    def test_sync_reports_committed_true_when_changes(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """sync should report committed=True when changes exist."""
        git_sync.init_repo()

        # Create file
        (temp_vault / 'new.md').write_text('content', encoding='utf-8')

        result = git_sync.sync()

        assert result['committed'] is True

    def test_sync_reports_committed_false_when_no_changes(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """sync should report committed=False when no changes."""
        git_sync.init_repo()

        # Sync without any changes
        result = git_sync.sync()

        assert result['committed'] is False

    def test_sync_does_not_push_without_remote(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """sync should not attempt push when no remote configured."""
        git_sync.init_repo()

        # Create file
        (temp_vault / 'test.md').write_text('content', encoding='utf-8')

        result = git_sync.sync()

        # No push should happen
        assert result['pushed'] is False
        assert result['pulled'] is False

    def test_sync_returns_empty_conflicts_list(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """sync should return empty conflicts list when no conflicts."""
        git_sync.init_repo()

        result = git_sync.sync()

        assert result['conflicts'] == []

    def test_sync_no_remote_does_nothing_when_auto_commit_disabled(
        self,
        temp_vault: Path,
    ) -> None:
        """sync should do nothing when auto_commit is False."""
        git_sync = GitVaultSync(
            vault_path=temp_vault,
            agent_id='test-agent',
            auto_commit=False,
        )
        git_sync.init_repo()

        # Create file
        (temp_vault / 'test.md').write_text('content', encoding='utf-8')

        result = git_sync.sync()

        # Should do nothing
        assert result['committed'] is False
        assert result['pushed'] is False
        assert result['pulled'] is False


@pytest.mark.skipif(not git_available(), reason='git not installed')
class TestGitVaultSyncStop:
    """Tests for stop() method."""

    def test_stop_does_final_commit(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """stop should commit any pending changes."""
        git_sync.init_repo()

        # Create file after init
        (temp_vault / 'final.md').write_text('final content', encoding='utf-8')

        # Stop should commit
        git_sync.stop()

        # Verify file is committed
        log_result = subprocess.run(
            ['git', 'log', '--oneline'],
            cwd=str(temp_vault),
            capture_output=True,
            text=True,
            check=True,
        )

        # Should have at least initial commit and final sync
        assert 'Auto-sync' in log_result.stdout or 'final' in log_result.stdout.lower()


@pytest.mark.skipif(not git_available(), reason='git not installed')
class TestGitVaultSyncGitignore:
    """Tests for .gitignore handling."""

    def test_gitignore_excludes_secrets(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """.gitignore should exclude secrets and sensitive files."""
        git_sync.init_repo()

        gitignore_path = temp_vault / '.gitignore'
        content = gitignore_path.read_text(encoding='utf-8')

        # Check key patterns
        assert '.env' in content
        assert '*.key' in content
        assert '*.pem' in content
        assert 'credentials/' in content
        assert 'tokens/' in content

    def test_gitignore_excludes_system_files(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """.gitignore should exclude system files."""
        git_sync.init_repo()

        gitignore_path = temp_vault / '.gitignore'
        content = gitignore_path.read_text(encoding='utf-8')

        assert '.internal/' in content
        assert '*.lock' in content
        assert '*.tmp' in content

    def test_vault_gitignore_constant_matches_file(
        self,
        temp_vault: Path,
        git_sync: GitVaultSync,
    ) -> None:
        """The VAULT_GITIGNORE constant should match created file."""
        git_sync.init_repo()

        gitignore_path = temp_vault / '.gitignore'
        content = gitignore_path.read_text(encoding='utf-8')

        assert content == VAULT_GITIGNORE
