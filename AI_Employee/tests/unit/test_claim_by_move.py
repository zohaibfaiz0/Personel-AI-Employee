"""Tests for claim-by-move mechanism in VaultManager.

Tests the atomic task claiming mechanism that prevents
double-work between cloud and local agents.
"""

from pathlib import Path

from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager


class TestClaimTask:
    """Tests for VaultManager.claim_task method."""

    def test_claim_task_moves_to_agent_folder(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that claim_task moves file to In_Progress/{agent_mode}/."""
        # Create a task file in Needs_Action
        filename = 'task_to_claim.md'
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Test task content',
        )
        vault_manager.write_task_file(filename, content, 'Needs_Action')

        # Claim the task
        result = vault_manager.claim_task(filename, 'Needs_Action', 'local-macbook')

        # Should return the new path
        assert result is not None
        assert result.name == filename
        assert 'In_Progress' in str(result)
        assert 'local' in str(result)

        # Original file should be gone
        original_path = vault_manager.vault_path / 'Needs_Action' / filename
        assert not original_path.exists()

        # New file should exist in agent folder
        assert result.exists()

    def test_claim_task_fails_if_already_claimed(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that claim_task returns None if file doesn't exist in source."""
        filename = 'already_claimed.md'

        # Create file and claim it with first agent
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Test task content',
        )
        vault_manager.write_task_file(filename, content, 'Needs_Action')
        result1 = vault_manager.claim_task(filename, 'Needs_Action', 'cloud-server')

        assert result1 is not None

        # Second agent tries to claim - should fail
        result2 = vault_manager.claim_task(filename, 'Needs_Action', 'local-macbook')

        assert result2 is None

    def test_two_agents_claiming_same_file(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that only one agent succeeds when both try to claim same file."""
        filename = 'contested_task.md'

        # Create file
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Contested task',
        )
        vault_manager.write_task_file(filename, content, 'Needs_Action')

        # First claim should succeed
        result1 = vault_manager.claim_task(filename, 'Needs_Action', 'cloud-01')
        assert result1 is not None

        # Second claim should fail (file no longer in source)
        result2 = vault_manager.claim_task(filename, 'Needs_Action', 'local-01')
        assert result2 is None

        # Verify file is in cloud agent's folder
        assert 'cloud' in str(result1)

    def test_claim_task_updates_frontmatter(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that claim_task adds agent to frontmatter."""
        filename = 'task_with_agent.md'
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Test task',
        )
        vault_manager.write_task_file(filename, content, 'Needs_Action')

        result = vault_manager.claim_task(filename, 'Needs_Action', 'local-testagent')

        assert result is not None

        # Read and verify frontmatter
        claimed_content = result.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(claimed_content)

        assert metadata.get('agent') == 'local-testagent'
        assert metadata.get('status') == 'in_progress'


class TestFindInProgress:
    """Tests for VaultManager.find_in_progress method."""

    def test_find_in_progress_finds_in_agent_folder(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test find_in_progress locates file in agent subfolder."""
        filename = 'claimed_task.md'

        # Create and claim a task
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Test task',
        )
        vault_manager.write_task_file(filename, content, 'Needs_Action')
        vault_manager.claim_task(filename, 'Needs_Action', 'cloud-server')

        # Find it
        result = vault_manager.find_in_progress(filename)

        assert result is not None
        path, agent_mode = result
        assert path.name == filename
        assert agent_mode == 'cloud'

    def test_find_in_progress_returns_none_if_not_found(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test find_in_progress returns None for non-existent file."""
        result = vault_manager.find_in_progress('nonexistent_task.md')
        assert result is None

    def test_find_in_progress_finds_top_level(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test find_in_progress finds files in top-level In_Progress (backward compat)."""
        filename = 'legacy_task.md'

        # Write directly to top-level In_Progress (simulating legacy behavior)
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Legacy task',
        )
        in_progress_path = vault_manager.vault_path / 'In_Progress' / filename
        in_progress_path.write_text(content, encoding='utf-8')

        # Find it
        result = vault_manager.find_in_progress(filename)

        assert result is not None
        _path, agent_mode = result
        assert agent_mode == 'unknown'  # Top-level files have unknown agent


class TestScanInProgress:
    """Tests for VaultManager.scan_in_progress method."""

    def test_scan_in_progress_with_agent_id(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test scan_in_progress filters by agent_id."""
        # Create and claim tasks for different agents
        for i, agent_id in enumerate(['cloud-01', 'local-01']):
            filename = f'task_{i}.md'
            content = generate_frontmatter(
                {'type': 'email', 'priority': 5},
                f'Task {i}',
            )
            vault_manager.write_task_file(filename, content, 'Needs_Action')
            vault_manager.claim_task(filename, 'Needs_Action', agent_id)

        # Scan for cloud agent
        cloud_files = vault_manager.scan_in_progress(agent_id='cloud-01')
        assert len(cloud_files) == 1
        assert cloud_files[0].name == 'task_0.md'

        # Scan for local agent
        local_files = vault_manager.scan_in_progress(agent_id='local-01')
        assert len(local_files) == 1
        assert local_files[0].name == 'task_1.md'

    def test_scan_in_progress_without_filter(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test scan_in_progress returns all files when no filter."""
        # Create and claim tasks for different agents
        for i, agent_id in enumerate(['cloud-01', 'local-01']):
            filename = f'task_all_{i}.md'
            content = generate_frontmatter(
                {'type': 'email', 'priority': 5},
                f'Task {i}',
            )
            vault_manager.write_task_file(filename, content, 'Needs_Action')
            vault_manager.claim_task(filename, 'Needs_Action', agent_id)

        # Scan all
        all_files = vault_manager.scan_in_progress()
        assert len(all_files) == 2

    def test_scan_in_progress_includes_top_level(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test scan_in_progress includes top-level files (backward compat)."""
        # Write directly to top-level In_Progress
        filename = 'legacy_in_progress.md'
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Legacy task',
        )
        in_progress_path = vault_manager.vault_path / 'In_Progress' / filename
        in_progress_path.write_text(content, encoding='utf-8')

        # Scan should include it
        files = vault_manager.scan_in_progress()
        assert any(f.name == filename for f in files)

    def test_scan_in_progress_sorted_by_name(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test scan_in_progress returns files sorted by name."""
        # Create tasks in non-alphabetical order
        for name in ['z_task.md', 'a_task.md', 'm_task.md']:
            content = generate_frontmatter(
                {'type': 'email', 'priority': 5},
                f'Task {name}',
            )
            vault_manager.write_task_file(name, content, 'Needs_Action')
            vault_manager.claim_task(name, 'Needs_Action', 'local-test')

        files = vault_manager.scan_in_progress(agent_id='local-test')

        # Should be sorted alphabetically
        names = [f.name for f in files]
        assert names == sorted(names)


class TestAgentSubfolderCreation:
    """Tests that agent subfolders are created."""

    def test_create_structure_creates_agent_subfolders(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that create_structure creates cloud and local subfolders."""
        vault_path = tmp_path / 'vault'
        vault_manager = VaultManager(vault_path)
        vault_manager.create_structure()

        cloud_folder = vault_path / 'In_Progress' / 'cloud'
        local_folder = vault_path / 'In_Progress' / 'local'

        assert cloud_folder.exists()
        assert cloud_folder.is_dir()
        assert local_folder.exists()
        assert local_folder.is_dir()

    def test_create_structure_creates_updates_folder(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that create_structure creates Updates folder."""
        vault_path = tmp_path / 'vault'
        vault_manager = VaultManager(vault_path)
        vault_manager.create_structure()

        updates_folder = vault_path / 'Updates'

        assert updates_folder.exists()
        assert updates_folder.is_dir()
