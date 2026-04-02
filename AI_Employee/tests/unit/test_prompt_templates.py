"""Tests for prompt templates module."""

from ai_employee.reasoning.prompt_templates import (
    DEFAULT_TEMPLATE,
    EMAIL_TRIAGE_TEMPLATE,
    FILE_ANALYSIS_TEMPLATE,
    SYSTEM_ALERT_TEMPLATE,
    build_prompt,
    get_prompt_template,
)


class TestGetPromptTemplate:
    """Tests for get_prompt_template function."""

    def test_email_returns_email_template(self) -> None:
        """Test that 'email' type returns EMAIL_TRIAGE_TEMPLATE."""
        template = get_prompt_template('email')
        assert template is EMAIL_TRIAGE_TEMPLATE

    def test_file_returns_file_template(self) -> None:
        """Test that 'file' type returns FILE_ANALYSIS_TEMPLATE."""
        template = get_prompt_template('file')
        assert template is FILE_ANALYSIS_TEMPLATE

    def test_system_alert_returns_alert_template(self) -> None:
        """Test that 'system_alert' returns SYSTEM_ALERT_TEMPLATE."""
        template = get_prompt_template('system_alert')
        assert template is SYSTEM_ALERT_TEMPLATE

    def test_unknown_type_returns_default(self) -> None:
        """Test that unknown task type returns DEFAULT_TEMPLATE."""
        template = get_prompt_template('unknown_type')
        assert template is DEFAULT_TEMPLATE

    def test_manual_type_returns_default(self) -> None:
        """Test that 'manual' task type returns DEFAULT_TEMPLATE."""
        template = get_prompt_template('manual')
        assert template is DEFAULT_TEMPLATE

    def test_empty_string_returns_default(self) -> None:
        """Test that empty string returns DEFAULT_TEMPLATE."""
        template = get_prompt_template('')
        assert template is DEFAULT_TEMPLATE


class TestBuildPrompt:
    """Tests for build_prompt function."""

    def test_substitutes_task_content(self) -> None:
        """Test that {task_content} is replaced with actual content."""
        prompt = build_prompt('email', 'Test content', 'Handbook', 'Goals')
        assert '{task_content}' not in prompt
        assert 'Test content' in prompt

    def test_substitutes_company_handbook(self) -> None:
        """Test that {company_handbook} is replaced with handbook content."""
        prompt = build_prompt('email', 'Content', 'Test Handbook', 'Goals')
        assert '{company_handbook}' not in prompt
        assert 'Test Handbook' in prompt

    def test_substitutes_business_goals(self) -> None:
        """Test that {business_goals} is replaced with goals content."""
        prompt = build_prompt('email', 'Content', 'Handbook', 'Test Goals')
        assert '{business_goals}' not in prompt
        assert 'Test Goals' in prompt

    def test_no_unresolved_placeholders(self) -> None:
        """Test that no {placeholder} patterns remain in output."""
        prompt = build_prompt('email', 'Content', 'Handbook', 'Goals')
        assert '{task_content}' not in prompt
        assert '{company_handbook}' not in prompt
        assert '{business_goals}' not in prompt

    def test_includes_task_content_text(self) -> None:
        """Test that the actual task text appears in the prompt."""
        content = '# New Task\n\nThis is a test task.'
        prompt = build_prompt('email', content, 'Handbook', 'Goals')
        assert '# New Task' in prompt
        assert 'This is a test task.' in prompt

    def test_includes_handbook_text(self) -> None:
        """Test that the actual handbook text appears in the prompt."""
        handbook = '# Company Handbook\n\nBe professional.'
        prompt = build_prompt('email', 'Content', handbook, 'Goals')
        assert '# Company Handbook' in prompt
        assert 'Be professional.' in prompt

    def test_includes_goals_text(self) -> None:
        """Test that the actual goals text appears in the prompt."""
        goals = '# Business Goals\n\nGrow revenue.'
        prompt = build_prompt('email', 'Content', 'Handbook', goals)
        assert '# Business Goals' in prompt
        assert 'Grow revenue.' in prompt

    def test_uses_correct_template_for_type(self) -> None:
        """Test that build_prompt selects the right template."""
        email_prompt = build_prompt('email', 'Content', 'Handbook', 'Goals')
        file_prompt = build_prompt('file', 'Content', 'Handbook', 'Goals')
        alert_prompt = build_prompt('system_alert', 'Content', 'Handbook', 'Goals')
        # Email template should mention email/incoming emails
        assert 'email' in email_prompt.lower()
        # File template should mention file/newly received files
        assert 'file' in file_prompt.lower()
        # Alert template should mention system alert
        assert 'system alert' in alert_prompt.lower()

    def test_email_prompt_has_email_instructions(self) -> None:
        """Test that email prompt mentions email-specific analysis."""
        prompt = build_prompt('email', 'Content', 'Handbook', 'Goals')
        assert 'email' in prompt.lower()
        assert 'incoming emails' in prompt.lower()

    def test_file_prompt_has_file_instructions(self) -> None:
        """Test that file prompt mentions file-specific analysis."""
        prompt = build_prompt('file', 'Content', 'Handbook', 'Goals')
        assert 'file' in prompt.lower()
        assert 'newly received files' in prompt.lower()

    def test_handles_multiline_content(self) -> None:
        """Test that multiline task content is properly substituted."""
        content = """# Title

Line 1
Line 2
Line 3"""
        prompt = build_prompt('email', content, 'Handbook', 'Goals')
        assert 'Line 1' in prompt
        assert 'Line 2' in prompt
        assert 'Line 3' in prompt

    def test_handles_special_characters_in_content(self) -> None:
        """Test that content with special chars doesn't break formatting."""
        content = 'File with $pecial chars & <html> tags and "quotes"'
        prompt = build_prompt('email', content, 'Handbook', 'Goals')
        assert '$pecial' in prompt
        assert '<html>' in prompt

    def test_handles_empty_handbook(self) -> None:
        """Test that empty handbook string is handled gracefully."""
        prompt = build_prompt('email', 'Content', '', 'Goals')
        assert '{company_handbook}' not in prompt
        assert '## Company Context' in prompt

    def test_handles_empty_goals(self) -> None:
        """Test that empty goals string is handled gracefully."""
        prompt = build_prompt('email', 'Content', 'Handbook', '')
        assert '{business_goals}' not in prompt
        assert '## Business Goals' in prompt

    def test_handles_curly_braces_in_content(self) -> None:
        """Test that curly braces in content don't cause issues."""
        # This is the key test for str.replace() vs str.format()
        content = 'Code example: {"key": "value", "nested": {"data": 123}}'
        prompt = build_prompt('email', content, 'Handbook', 'Goals')
        # Check that the content with curly braces is preserved
        assert content in prompt
        assert '"key": "value"' in prompt
        assert 'nested' in prompt

    def test_unknown_type_uses_default_template(self) -> None:
        """Test that unknown task type uses default template."""
        prompt = build_prompt('random_type', 'Content', 'Handbook', 'Goals')
        assert 'Content' in prompt
        assert 'Handbook' in prompt
        assert 'Goals' in prompt


class TestTemplateStructure:
    """Tests for template content and structure."""

    def test_email_template_has_analysis_section(self) -> None:
        """Test that email template instructs Claude to produce ### Analysis."""
        assert '### Analysis' in EMAIL_TRIAGE_TEMPLATE

    def test_email_template_has_priority_section(self) -> None:
        """Test that template has ### Priority Assessment."""
        assert '### Priority Assessment' in EMAIL_TRIAGE_TEMPLATE

    def test_email_template_has_actions_section(self) -> None:
        """Test that template has ### Recommended Actions."""
        assert '### Recommended Actions' in EMAIL_TRIAGE_TEMPLATE

    def test_email_template_has_approval_section(self) -> None:
        """Test that template has ### Approval Requests."""
        assert '### Approval Requests' in EMAIL_TRIAGE_TEMPLATE

    def test_file_template_has_all_sections(self) -> None:
        """Test that file template has all 4 required sections."""
        assert '### Analysis' in FILE_ANALYSIS_TEMPLATE
        assert '### Priority Assessment' in FILE_ANALYSIS_TEMPLATE
        assert '### Recommended Actions' in FILE_ANALYSIS_TEMPLATE
        assert '### Approval Requests' in FILE_ANALYSIS_TEMPLATE

    def test_alert_template_has_all_sections(self) -> None:
        """Test that alert template has all 4 required sections."""
        assert '### Analysis' in SYSTEM_ALERT_TEMPLATE
        assert '### Priority Assessment' in SYSTEM_ALERT_TEMPLATE
        assert '### Recommended Actions' in SYSTEM_ALERT_TEMPLATE
        assert '### Approval Requests' in SYSTEM_ALERT_TEMPLATE

    def test_default_template_has_all_sections(self) -> None:
        """Test that default template has all 4 required sections."""
        assert '### Analysis' in DEFAULT_TEMPLATE
        assert '### Priority Assessment' in DEFAULT_TEMPLATE
        assert '### Recommended Actions' in DEFAULT_TEMPLATE
        assert '### Approval Requests' in DEFAULT_TEMPLATE

    def test_all_templates_have_task_content_placeholder(self) -> None:
        """Test that all templates contain {task_content}."""
        assert '{task_content}' in EMAIL_TRIAGE_TEMPLATE
        assert '{task_content}' in FILE_ANALYSIS_TEMPLATE
        assert '{task_content}' in SYSTEM_ALERT_TEMPLATE
        assert '{task_content}' in DEFAULT_TEMPLATE

    def test_all_templates_have_handbook_placeholder(self) -> None:
        """Test that all templates contain {company_handbook}."""
        assert '{company_handbook}' in EMAIL_TRIAGE_TEMPLATE
        assert '{company_handbook}' in FILE_ANALYSIS_TEMPLATE
        assert '{company_handbook}' in SYSTEM_ALERT_TEMPLATE
        assert '{company_handbook}' in DEFAULT_TEMPLATE

    def test_all_templates_have_goals_placeholder(self) -> None:
        """Test that all templates contain {business_goals}."""
        assert '{business_goals}' in EMAIL_TRIAGE_TEMPLATE
        assert '{business_goals}' in FILE_ANALYSIS_TEMPLATE
        assert '{business_goals}' in SYSTEM_ALERT_TEMPLATE
        assert '{business_goals}' in DEFAULT_TEMPLATE

    def test_email_template_mentions_email(self) -> None:
        """Test that email template mentions email analysis."""
        assert 'email' in EMAIL_TRIAGE_TEMPLATE.lower()

    def test_alert_template_mentions_system_alert(self) -> None:
        """Test that alert template mentions system alert assessment."""
        assert 'system alert' in SYSTEM_ALERT_TEMPLATE.lower()


class TestTemplateConstants:
    """Tests for template constant definitions."""

    def test_email_template_is_string(self) -> None:
        """Test that EMAIL_TRIAGE_TEMPLATE is a string."""
        assert isinstance(EMAIL_TRIAGE_TEMPLATE, str)

    def test_file_template_is_string(self) -> None:
        """Test that FILE_ANALYSIS_TEMPLATE is a string."""
        assert isinstance(FILE_ANALYSIS_TEMPLATE, str)

    def test_alert_template_is_string(self) -> None:
        """Test that SYSTEM_ALERT_TEMPLATE is a string."""
        assert isinstance(SYSTEM_ALERT_TEMPLATE, str)

    def test_default_template_is_string(self) -> None:
        """Test that DEFAULT_TEMPLATE is a string."""
        assert isinstance(DEFAULT_TEMPLATE, str)

    def test_templates_are_non_empty(self) -> None:
        """Test that all templates have substantial content."""
        assert len(EMAIL_TRIAGE_TEMPLATE) > 100
        assert len(FILE_ANALYSIS_TEMPLATE) > 100
        assert len(SYSTEM_ALERT_TEMPLATE) > 100
        assert len(DEFAULT_TEMPLATE) > 100

    def test_email_template_distinct_from_default(self) -> None:
        """Test that email template is different from default."""
        assert EMAIL_TRIAGE_TEMPLATE != DEFAULT_TEMPLATE

    def test_file_template_distinct_from_default(self) -> None:
        """Test that file template is different from default."""
        assert FILE_ANALYSIS_TEMPLATE != DEFAULT_TEMPLATE
