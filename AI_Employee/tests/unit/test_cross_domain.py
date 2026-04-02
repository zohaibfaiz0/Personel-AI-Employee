"""Tests for cross-domain integration (personal/business).

Tests domain field in Task model, VaultManager domain support,
and domain-aware prompt building.
"""

from pathlib import Path

from ai_employee.models.task import Task
from ai_employee.utils.vault import VaultManager


class TestTaskDomainField:
    """Tests for domain field in Task model."""

    def test_task_accepts_domain_field(self) -> None:
        """Test that Task accepts domain field."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
            domain='personal',
        )
        assert task.domain == 'personal'

    def test_task_domain_defaults_to_none(self) -> None:
        """Test that domain defaults to None."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        assert task.domain is None

    def test_from_frontmatter_reads_domain(self) -> None:
        """Test that from_frontmatter reads domain field."""
        data = {
            'type': 'email',
            'created': '2026-01-07T10:30:00Z',
            'status': 'pending',
            'priority': 'high',
            'source': 'gmail_watcher',
            'domain': 'business',
        }
        task = Task.from_frontmatter(data)
        assert task.domain == 'business'

    def test_from_frontmatter_handles_missing_domain(self) -> None:
        """Test that from_frontmatter handles missing domain."""
        data = {
            'type': 'email',
            'created': '2026-01-07T10:30:00Z',
            'status': 'pending',
            'priority': 'high',
            'source': 'gmail_watcher',
        }
        task = Task.from_frontmatter(data)
        assert task.domain is None

    def test_to_frontmatter_includes_domain(self) -> None:
        """Test that to_frontmatter includes domain if set."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
            domain='personal',
        )
        data = task.to_frontmatter()
        assert 'domain' in data
        assert data['domain'] == 'personal'

    def test_to_frontmatter_excludes_domain_if_none(self) -> None:
        """Test that to_frontmatter excludes domain if None."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
            domain=None,
        )
        data = task.to_frontmatter()
        assert 'domain' not in data

    def test_validate_accepts_valid_domain(self) -> None:
        """Test that validate accepts valid domains."""
        for domain in ['personal', 'business']:
            task = Task(
                type='email',
                created='2026-01-07T10:30:00Z',
                status='pending',
                priority='high',
                source='gmail_watcher',
                domain=domain,
            )
            errors = task.validate()
            # No domain-related errors
            assert not any('domain' in e.lower() for e in errors)

    def test_validate_rejects_invalid_domain(self) -> None:
        """Test that validate rejects invalid domains."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
            domain='invalid_domain',
        )
        errors = task.validate()
        assert any('domain' in e.lower() for e in errors)

    def test_valid_domains_constant(self) -> None:
        """Test VALID_DOMAINS constant exists and has expected values."""
        assert hasattr(Task, 'VALID_DOMAINS')
        assert 'personal' in Task.VALID_DOMAINS
        assert 'business' in Task.VALID_DOMAINS


class TestVaultManagerDomainSupport:
    """Tests for VaultManager domain support."""

    def test_read_personal_goals_returns_default_if_missing(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that read_personal_goals returns default if file missing."""
        vault = VaultManager(tmp_path)
        vault.create_structure()

        content = vault.read_personal_goals()
        assert 'Personal Goals' in content

    def test_read_personal_goals_reads_file_if_present(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that read_personal_goals reads file if present."""
        vault = VaultManager(tmp_path)
        vault.create_structure()

        # Write custom content
        config_dir = tmp_path / 'Config'
        config_dir.mkdir(parents=True, exist_ok=True)
        goals_file = config_dir / 'Personal_Goals.md'
        goals_file.write_text('# My Personal Goals\n\n- Exercise daily\n', encoding='utf-8')

        content = vault.read_personal_goals()
        assert 'My Personal Goals' in content
        assert 'Exercise daily' in content

    def test_ensure_config_templates_creates_missing_files(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that ensure_config_templates creates missing files."""
        vault = VaultManager(tmp_path)
        vault.ensure_config_templates()

        config_dir = tmp_path / 'Config'
        assert (config_dir / 'Personal_Goals.md').exists()
        assert (config_dir / 'Business_Goals.md').exists()
        assert (config_dir / 'Company_Handbook.md').exists()

    def test_ensure_config_templates_does_not_overwrite_existing(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that ensure_config_templates does not overwrite existing files."""
        vault = VaultManager(tmp_path)

        # Create custom file first
        config_dir = tmp_path / 'Config'
        config_dir.mkdir(parents=True, exist_ok=True)
        goals_file = config_dir / 'Personal_Goals.md'
        custom_content = '# My Custom Goals\n'
        goals_file.write_text(custom_content, encoding='utf-8')

        # Call ensure_config_templates
        vault.ensure_config_templates()

        # Check content is unchanged
        content = goals_file.read_text(encoding='utf-8')
        assert content == custom_content

    def test_create_structure_calls_ensure_config_templates(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that create_structure creates config templates."""
        vault = VaultManager(tmp_path)
        vault.create_structure()

        # Config templates should exist
        config_dir = tmp_path / 'Config'
        assert (config_dir / 'Personal_Goals.md').exists()


class TestDomainAwarePrompts:
    """Tests for domain-aware prompt building."""

    def test_build_prompt_accepts_domain_parameter(self) -> None:
        """Test that build_prompt accepts domain parameter."""
        from ai_employee.reasoning.prompt_templates import build_prompt

        # Should not raise
        prompt = build_prompt(
            task_type='email',
            task_content='# Test',
            company_handbook='# Handbook',
            business_goals='# Business Goals',
            personal_goals='# Personal Goals',
            domain='personal',
        )
        assert isinstance(prompt, str)

    def test_build_prompt_personal_domain(self) -> None:
        """Test that personal domain uses personal goals."""
        from ai_employee.reasoning.prompt_templates import build_prompt

        prompt = build_prompt(
            task_type='email',
            task_content='# Test',
            company_handbook='# Handbook',
            business_goals='# Business Goals',
            personal_goals='# My Personal Goals',
            domain='personal',
        )

        # Should contain personal context but not business goals
        assert 'Personal Context' in prompt
        assert 'My Personal Goals' in prompt

    def test_build_prompt_business_domain(self) -> None:
        """Test that business domain uses handbook and business goals."""
        from ai_employee.reasoning.prompt_templates import build_prompt

        prompt = build_prompt(
            task_type='email',
            task_content='# Test',
            company_handbook='# Company Handbook',
            business_goals='# Business Goals',
            personal_goals='# Personal Goals',
            domain='business',
        )

        # Should contain company handbook and business goals
        assert 'Company Handbook' in prompt
        assert 'Business Goals' in prompt

    def test_build_prompt_no_domain_includes_both(self) -> None:
        """Test that no domain includes both contexts."""
        from ai_employee.reasoning.prompt_templates import build_prompt

        prompt = build_prompt(
            task_type='email',
            task_content='# Test',
            company_handbook='# Company Handbook',
            business_goals='# Business Goals',
            personal_goals='# Personal Goals',
            domain=None,
        )

        # Should contain both (backward compatible)
        assert 'Company Handbook' in prompt
        assert 'Business Goals' in prompt
