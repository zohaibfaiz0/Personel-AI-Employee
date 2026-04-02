"""Tests for Claude project configuration files."""

from pathlib import Path


def test_claude_md_exists() -> None:
    """Test that CLAUDE.md exists."""
    claude_md = Path(__file__).parent.parent.parent / 'claude' / 'CLAUDE.md'
    assert claude_md.exists(), 'CLAUDE.md should exist'


def test_claude_md_content() -> None:
    """Test that CLAUDE.md contains core commands."""
    claude_md = Path(__file__).parent.parent.parent / 'claude' / 'CLAUDE.md'
    content = claude_md.read_text(encoding='utf-8')
    assert 'Core Commands' in content, 'CLAUDE.md should have Core Commands section'
    assert 'Coding Standards' in content, 'CLAUDE.md should have Coding Standards section'
    assert 'uv run pytest' in content, 'CLAUDE.md should mention pytest command'
    assert 'uv run ruff' in content, 'CLAUDE.md should mention ruff command'


def test_skills_md_exists() -> None:
    """Test that SKILLS.md exists."""
    skills_md = Path(__file__).parent.parent.parent / 'claude' / 'SKILLS.md'
    assert skills_md.exists(), 'SKILLS.md should exist'


def test_skills_md_content() -> None:
    """Test that SKILLS.md defines the 4 core skills."""
    skills_md = Path(__file__).parent.parent.parent / 'claude' / 'SKILLS.md'
    content = skills_md.read_text(encoding='utf-8')
    assert 'Email Triage' in content, 'SKILLS.md should define Email Triage skill'
    assert 'File Analysis' in content, 'SKILLS.md should define File Analysis skill'
    assert 'Plan Generation' in content, 'SKILLS.md should define Plan Generation skill'
    assert 'Approval Creation' in content, 'SKILLS.md should define Approval Creation skill'
