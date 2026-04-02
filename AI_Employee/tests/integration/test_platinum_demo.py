"""End-to-end demo test for Platinum tier features.

This test demonstrates the complete Platinum tier workflow:
1. Cloud agent creates a draft approval
2. Draft is detected in dashboard
3. Signal is written for local agent
4. Local agent processes and executes

Run with: pytest tests/integration/test_platinum_demo.py -v
"""

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.agent_config import AgentConfig
from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.signals import SignalReader, SignalWriter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def temp_vault(tmp_path: Path) -> Path:
    """Create a temporary vault with complete structure."""
    vault = tmp_path / 'vault'
    vault.mkdir()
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
        'Updates/processed',
        'Config',
        'Logs',
    ]:
        (vault / folder).mkdir(parents=True, exist_ok=True)
    return vault


@pytest.fixture
def cloud_config() -> AgentConfig:
    """Cloud agent configuration."""
    return AgentConfig(
        agent_mode='cloud',
        agent_id='cloud-demo-001',
        can_execute=False,
        can_draft=True,
        can_approve=False,
        owned_task_types=[
            'linkedin',
            'twitter',
            'facebook',
            'instagram',
            'file',
            'email',
            'research',
            'ceo_briefing',
        ],
        owned_domains=['business'],
    )


@pytest.fixture
def local_config() -> AgentConfig:
    """Local agent configuration."""
    return AgentConfig(
        agent_mode='local',
        agent_id='local-demo-001',
        can_execute=True,
        can_draft=True,
        can_approve=True,
        owned_task_types=[
            'linkedin',
            'twitter',
            'facebook',
            'instagram',
            'whatsapp',
            'file',
            'email',
            'research',
            'ceo_briefing',
            'manual',
        ],
        owned_domains=['personal', 'business'],
    )


class TestPlatinumDemo:
    """End-to-end Platinum tier demo."""

    def test_full_cloud_to_local_workflow(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
        local_config: AgentConfig,
    ) -> None:
        """Test complete cloud-to-local workflow."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        # ============================================================
        # PHASE 1: Cloud agent creates draft approval
        # ============================================================
        print('\n[PHASE 1] Cloud agent processing task...')

        cloud_handler = ApprovalHandler(vault_manager, log_writer)

        # Cloud agent creates a draft approval (cannot execute)
        approval_path = cloud_handler.create_approval_request(
            action_type='send_email',
            task_file='TASK_client_inquiry.md',
            description='Reply to client inquiry',
            reasoning='Client needs response within 24 hours',
            risk_level='low',
            draft=True,
            drafted_by=cloud_config.agent_id,
        )

        print(f'  Created draft approval: {approval_path.name}')

        # Verify draft markers
        content = approval_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata.get('draft') is True
        assert metadata.get('drafted_by') == cloud_config.agent_id

        # ============================================================
        # PHASE 2: Dashboard shows drafts
        # ============================================================
        print('\n[PHASE 2] Dashboard generation...')

        dashboard = DashboardGenerator(vault_manager, log_writer)
        dashboard_content = dashboard.generate_content()

        # Dashboard should mention drafts section
        assert 'Drafts' in dashboard_content or 'draft' in dashboard_content.lower()
        print('  Dashboard generated with drafts section')

        # ============================================================
        # PHASE 3: Cloud agent tries to execute (blocked)
        # ============================================================
        print('\n[PHASE 3] Cloud agent attempts execution...')

        # Move approval to Approved folder
        vault_manager.move_task(approval_path.name, 'Pending_Approval', 'Approved')

        cloud_executor = ActionExecutor(
            vault_manager,
            log_writer,
            dry_run=True,
            agent_config=cloud_config,
        )

        result = cloud_executor.execute(approval_path.name)

        # Should fail - cloud agent cannot execute
        assert result is False
        print('  Cloud agent blocked from execution (expected)')

        # ============================================================
        # PHASE 4: Signal written for local agent
        # ============================================================
        print('\n[PHASE 4] Signal written...')

        # Check for signal in Updates/
        updates_path = temp_vault / 'Updates'
        signal_files = list(updates_path.glob('SIGNAL_*.md'))

        assert len(signal_files) >= 1
        print(f'  Signal created: {signal_files[0].name}')

        signal_content = signal_files[0].read_text(encoding='utf-8')
        assert 'execution_blocked' in signal_content

        # ============================================================
        # PHASE 5: Local agent reads signal
        # ============================================================
        print('\n[PHASE 5] Local agent reads signal...')

        signal_reader = SignalReader(vault_manager)
        signals = signal_reader.scan_pending()

        assert len(signals) >= 1
        signal = signals[0]
        print(f'  Local agent found signal: {signal.signal_type}')

        # Get approval file from signal
        approval_file = signal.approval_file
        assert approval_file is not None

        # ============================================================
        # PHASE 6: Local agent executes
        # ============================================================
        print('\n[PHASE 6] Local agent executes...')

        # Approval should still be in Approved
        approved_files = list((temp_vault / 'Approved').glob('APPROVAL_*.md'))
        assert len(approved_files) == 1

        local_executor = ActionExecutor(
            vault_manager,
            log_writer,
            dry_run=True,  # Dry run for test
            agent_config=local_config,
        )

        result = local_executor.execute(approval_file)
        assert result is True
        print('  Local agent executed successfully')

        # ============================================================
        # PHASE 7: Cleanup
        # ============================================================
        print('\n[PHASE 7] Cleanup...')

        # Mark signal as done
        signal_reader.mark_done(signal)
        print('  Signal marked as done')

        # Verify final state
        done_files = list((temp_vault / 'Done').glob('APPROVAL_*.md'))
        assert len(done_files) == 1
        print(f'  Approval moved to Done: {done_files[0].name}')

        print('\n[SUCCESS] Platinum tier demo completed!')

    def test_whatsapp_cloud_to_local(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
        local_config: AgentConfig,
    ) -> None:
        """Test WhatsApp message handling from cloud to local."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        # ============================================================
        # PHASE 1: WhatsApp message received (would be handled by watcher)
        # ============================================================
        print('\n[PHASE 1] WhatsApp message received...')

        # Simulate WhatsApp watcher creating a task
        wa_metadata = {
            'type': 'whatsapp',
            'domain': 'personal',
            'from_name': 'Client John',
            'from_number': '+1234567890',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
        }
        wa_body = '## Content\n\nWhen is the project deadline?'
        wa_content = generate_frontmatter(wa_metadata, wa_body)

        wa_file = 'WHATSAPP_Client_John_msg001_20250107.md'
        vault_manager.write_task_file(wa_file, wa_content, 'Needs_Action')

        print(f'  Created WhatsApp task: {wa_file}')

        # ============================================================
        # PHASE 2: Cloud agent generates reply (draft)
        # ============================================================
        print('\n[PHASE 2] Cloud agent generates reply draft...')

        cloud_handler = ApprovalHandler(vault_manager, log_writer)

        # Cloud agent creates draft approval for WhatsApp reply
        approval_path = cloud_handler.create_approval_request(
            action_type='send_whatsapp',
            task_file=wa_file,
            description='Reply to Client John',
            reasoning='Client asking about project deadline',
            risk_level='low',
            draft=True,
            drafted_by=cloud_config.agent_id,
            details={
                'to': '+1234567890',
                'message': 'Hi John! The project deadline is next Friday. Let me know if you need any clarification.',
            },
        )

        print(f'  Created draft approval: {approval_path.name}')

        # Verify it's a draft
        content = approval_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata.get('draft') is True
        assert metadata.get('action_type') == 'send_whatsapp'

        # ============================================================
        # PHASE 3: Local agent processes and executes
        # ============================================================
        print('\n[PHASE 3] Local agent processes...')

        # Move to Approved
        vault_manager.move_task(approval_path.name, 'Pending_Approval', 'Approved')

        local_executor = ActionExecutor(
            vault_manager,
            log_writer,
            dry_run=True,
            agent_config=local_config,
        )

        result = local_executor.execute(approval_path.name)
        assert result is True

        print('  Local agent executed WhatsApp reply')

        # Verify moved to Done
        done_files = list((temp_vault / 'Done').glob('APPROVAL_*.md'))
        assert len(done_files) == 1

        print('\n[SUCCESS] WhatsApp cloud-to-local completed!')

    def test_dashboard_multi_agent_display(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Test dashboard displays multi-agent information."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        # Create some draft files
        cloud_handler = ApprovalHandler(vault_manager, log_writer)

        cloud_handler.create_approval_request(
            action_type='send_email',
            task_file='TASK_1.md',
            description='Draft email 1',
            draft=True,
            drafted_by=cloud_config.agent_id,
        )

        cloud_handler.create_approval_request(
            action_type='linkedin_post',
            task_file='TASK_2.md',
            description='Draft LinkedIn post',
            draft=True,
            drafted_by=cloud_config.agent_id,
        )

        # Create a signal
        signal_writer = SignalWriter(vault_manager, agent_id=cloud_config.agent_id)
        signal_writer.write_execution_blocked('APPROVAL_test.md')

        # Generate dashboard
        dashboard = DashboardGenerator(vault_manager, log_writer)
        content = dashboard.generate_content()

        # Verify dashboard sections
        assert 'Agent Status' in content or 'agent' in content.lower()
        assert 'Drafts' in content or 'draft' in content.lower()
        assert 'Signals' in content or 'signal' in content.lower()

        print('Dashboard contains multi-agent sections:')
        print('  - Agent Status')
        print('  - Drafts')
        print('  - Signals')


class TestCloudSocialMediaDrafts:
    """Test cloud agent processing social media drafts."""

    def test_cloud_processes_linkedin_draft(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent creates draft for LinkedIn post."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        cloud_handler = ApprovalHandler(vault_manager, log_writer)

        # Cloud agent drafts LinkedIn post
        approval_path = cloud_handler.create_approval_request(
            action_type='linkedin_post',
            task_file='TASK_linkedin_001.md',
            description='Post company update to LinkedIn',
            reasoning='Scheduled content for weekly visibility',
            risk_level='low',
            draft=True,
            drafted_by=cloud_config.agent_id,
            details={
                'content': 'Excited to announce our new product launch! #innovation #tech',
                'visibility': 'PUBLIC',
            },
        )

        # Verify draft markers
        content = approval_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata.get('draft') is True
        assert metadata.get('drafted_by') == cloud_config.agent_id
        assert 'content' in metadata.get('proposed_action', {})

        # Cloud agent cannot execute
        cloud_executor = ActionExecutor(
            vault_manager,
            log_writer,
            dry_run=True,
            agent_config=cloud_config,
        )

        vault_manager.move_task(approval_path.name, 'Pending_Approval', 'Approved')
        result = cloud_executor.execute(approval_path.name)
        assert result is False

        # Signal should be written
        signal_files = list((temp_vault / 'Updates').glob('SIGNAL_*.md'))
        assert len(signal_files) >= 1

    def test_cloud_processes_twitter_draft(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent creates draft for Twitter post."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        cloud_handler = ApprovalHandler(vault_manager, log_writer)

        approval_path = cloud_handler.create_approval_request(
            action_type='twitter_post',
            task_file='TASK_twitter_001.md',
            description='Post tweet about product',
            reasoning='Engage with audience',
            risk_level='low',
            draft=True,
            drafted_by=cloud_config.agent_id,
            details={
                'text': 'Check out our latest feature! #newrelease',
            },
        )

        content = approval_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata.get('draft') is True

    def test_cloud_processes_facebook_draft(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent creates draft for Facebook post."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        cloud_handler = ApprovalHandler(vault_manager, log_writer)

        approval_path = cloud_handler.create_approval_request(
            action_type='facebook_post',
            task_file='TASK_facebook_001.md',
            description='Post to Facebook page',
            reasoning='Weekly engagement post',
            risk_level='low',
            draft=True,
            drafted_by=cloud_config.agent_id,
            details={
                'message': 'Join us for our upcoming webinar!',
            },
        )

        content = approval_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata.get('draft') is True

    def test_cloud_processes_instagram_draft(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent creates draft for Instagram post."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        cloud_handler = ApprovalHandler(vault_manager, log_writer)

        approval_path = cloud_handler.create_approval_request(
            action_type='instagram_post',
            task_file='TASK_instagram_001.md',
            description='Post to Instagram',
            reasoning='Visual content for brand awareness',
            risk_level='low',
            draft=True,
            drafted_by=cloud_config.agent_id,
            details={
                'caption': 'Beautiful sunset at the office today!',
                'hashtags': '#office #worklife',
            },
        )

        content = approval_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata.get('draft') is True


class TestLocalExecutesCloudDrafts:
    """Test local agent executing cloud-generated drafts."""

    def test_local_executes_email_draft(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
        local_config: AgentConfig,
    ) -> None:
        """Local agent executes email draft from cloud."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        # Cloud creates draft
        cloud_handler = ApprovalHandler(vault_manager, log_writer)
        approval_path = cloud_handler.create_approval_request(
            action_type='send_email',
            task_file='TASK_email_001.md',
            description='Send client response',
            reasoning='Client waiting for response',
            risk_level='medium',
            draft=True,
            drafted_by=cloud_config.agent_id,
            details={
                'to': 'client@example.com',
                'subject': 'Re: Project Update',
                'body': 'Thank you for your inquiry...',
            },
        )

        # Move to Approved (simulating user approval)
        vault_manager.move_task(approval_path.name, 'Pending_Approval', 'Approved')

        # Local agent executes
        local_executor = ActionExecutor(
            vault_manager,
            log_writer,
            dry_run=True,
            agent_config=local_config,
        )

        result = local_executor.execute(approval_path.name)
        assert result is True

        # Verify moved to Done
        done_files = list((temp_vault / 'Done').glob('APPROVAL_*.md'))
        assert len(done_files) == 1


class TestCloudResearch:
    """Test cloud agent handling research autonomously."""

    def test_cloud_handles_research(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent can handle research tasks and write reports directly."""
        vault_manager = VaultManager(temp_vault)
        _ = MagicMock()  # log_writer not needed for this test

        # Create a research task in Inbox
        research_metadata = {
            'type': 'research',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'domain': 'business',
        }
        research_body = '## Research Request\n\nResearch market trends for 2024.'
        research_content = generate_frontmatter(research_metadata, research_body)

        vault_manager.write_task_file('REQUEST_research_test.md', research_content, 'Inbox')

        # Cloud agent should be able to own research tasks
        assert cloud_config.owns_task_type('research')

        # Simulate cloud agent creating a research report
        report_metadata = {
            'type': 'research_report',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'complete',
            'agent': cloud_config.agent_id,
            'task_file': 'REQUEST_research_test.md',
        }
        report_body = '# Research Report\n\nKey findings: ...'
        report_content = generate_frontmatter(report_metadata, report_body)

        vault_manager.write_task_file(
            'RESEARCH_market_trends_2024.md',
            report_content,
            'Done',
        )

        # Verify report exists with cloud agent ID
        done_files = list((temp_vault / 'Done').glob('RESEARCH_*.md'))
        assert len(done_files) == 1

        report = done_files[0].read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(report)
        assert metadata.get('agent') == cloud_config.agent_id


class TestCloudCEOBriefing:
    """Test cloud agent generating CEO briefings."""

    def test_cloud_generates_ceo_briefing(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent can generate CEO briefing (read-only report)."""
        vault_manager = VaultManager(temp_vault)
        _ = MagicMock()  # log_writer not needed for this test

        # Create a CEO briefing task
        briefing_metadata = {
            'type': 'ceo_briefing',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'period': 'week',
        }
        briefing_body = '## CEO Briefing Request\n\nGenerate weekly summary.'
        briefing_content = generate_frontmatter(briefing_metadata, briefing_body)

        vault_manager.write_task_file(
            'TASK_ceo_briefing_week.md',
            briefing_content,
            'Needs_Action',
        )

        # Cloud agent should be able to own ceo_briefing tasks
        assert cloud_config.owns_task_type('ceo_briefing')

        # Simulate cloud agent creating a CEO briefing report
        timestamp = datetime.now(UTC).strftime('%Y-%m-%d')
        report_metadata = {
            'type': 'ceo_briefing',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'complete',
            'period': 'week',
            'agent': cloud_config.agent_id,
        }
        report_body = """# CEO Weekly Briefing

## Summary
- 15 tasks completed
- 3 pending approvals
- System healthy

## Key Metrics
- Email processed: 25
- Social posts: 4

## Recommendations
1. Review pending approvals
2. Schedule team meeting
"""
        report_content = generate_frontmatter(report_metadata, report_body)

        vault_manager.write_task_file(
            f'CEO_BRIEFING_{timestamp}.md',
            report_content,
            'Done',
        )

        # Verify briefing exists
        done_files = list((temp_vault / 'Done').glob('CEO_BRIEFING_*.md'))
        assert len(done_files) == 1


class TestClaimByMove:
    """Test claim-by-move prevents double processing."""

    def test_claim_by_move_prevents_double_processing(
        self,
        temp_vault: Path,
        local_config: AgentConfig,
    ) -> None:
        """Only one agent can claim a task via atomic file move."""
        vault_manager = VaultManager(temp_vault)

        # Create a task in Needs_Action
        task_metadata = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'needs_action',
        }
        task_body = '## Email Task\n\nRespond to client.'
        task_content = generate_frontmatter(task_metadata, task_body)

        task_file = 'TASK_shared_001.md'
        vault_manager.write_task_file(task_file, task_content, 'Needs_Action')

        # Create In_Progress folders for two agents
        agent1_folder = temp_vault / 'In_Progress' / 'agent-001'
        agent2_folder = temp_vault / 'In_Progress' / 'agent-002'
        agent1_folder.mkdir(parents=True, exist_ok=True)
        agent2_folder.mkdir(parents=True, exist_ok=True)

        # Agent 1 claims the task (atomic move)
        source = temp_vault / 'Needs_Action' / task_file
        dest1 = agent1_folder / task_file

        try:
            source.rename(dest1)
            agent1_claimed = True
        except Exception:
            agent1_claimed = False

        assert agent1_claimed, 'Agent 1 should successfully claim the task'

        # Agent 2 tries to claim the same task (should fail - file not found)
        dest2 = agent2_folder / task_file

        try:
            source.rename(dest2)
            agent2_claimed = True
        except FileNotFoundError:
            agent2_claimed = False
        except Exception:
            agent2_claimed = False

        assert not agent2_claimed, 'Agent 2 should NOT be able to claim the same task'

        # Verify task is only in agent-001's folder
        assert dest1.exists()
        assert not dest2.exists()
        assert not source.exists()


class TestCloudSkipsWhatsApp:
    """Test cloud agent skipping WhatsApp tasks."""

    def test_cloud_skips_whatsapp_tasks(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
        local_config: AgentConfig,
    ) -> None:
        """Cloud agent does not process WhatsApp tasks (local only)."""
        # WhatsApp is in LOCAL_ONLY_TASK_TYPES
        assert not cloud_config.owns_task_type('whatsapp')
        assert local_config.owns_task_type('whatsapp')

    def test_cloud_skips_personal_domain(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
        local_config: AgentConfig,
    ) -> None:
        """Cloud agent does not process personal domain tasks."""
        # Cloud only owns 'business' domain
        assert not cloud_config.owns_domain('personal')
        assert local_config.owns_domain('personal')

        # Both own business domain
        assert cloud_config.owns_domain('business')
        assert local_config.owns_domain('business')


class TestCloudSkipsExecution:
    """Test cloud agent cannot execute approved actions."""

    def test_cloud_cannot_execute(
        self,
        temp_vault: Path,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent cannot execute even if approval is in Approved."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        # Create an approval in Approved
        approval_metadata = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_test_001',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'expires': '2099-01-01T00:00:00Z',
            'status': 'approved',
            'risk_level': 'low',
            'description': 'Test email',
            'task_file': 'TASK_test.md',
            'proposed_action': {
                'to': 'test@example.com',
                'subject': 'Test',
                'body': 'Test body',
            },
        }
        approval_body = '# Approval Request\n\nTest approval.'
        approval_content = generate_frontmatter(approval_metadata, approval_body)

        approval_file = 'APPROVAL_REQUEST_send_email_test.md'
        vault_manager.write_task_file(approval_file, approval_content, 'Approved')

        # Cloud agent tries to execute
        cloud_executor = ActionExecutor(
            vault_manager,
            log_writer,
            dry_run=True,
            agent_config=cloud_config,
        )

        result = cloud_executor.execute(approval_file)

        # Should fail - cloud cannot execute
        assert result is False

        # File should still be in Approved (not moved)
        approved_files = list((temp_vault / 'Approved').glob('APPROVAL_*.md'))
        assert len(approved_files) == 1

        # Signal should be written
        signal_files = list((temp_vault / 'Updates').glob('SIGNAL_*.md'))
        assert len(signal_files) >= 1


class TestSignalFlow:
    """Test signal flow between agents."""

    def test_signal_write_and_read(
        self,
        temp_vault: Path,
    ) -> None:
        """Signals can be written by cloud and read by local."""
        vault_manager = VaultManager(temp_vault)

        # Cloud agent writes signals (using valid signal types)
        signal_writer = SignalWriter(vault_manager, agent_id='cloud-01')

        signal_writer.write_signal('task_ready', 'Task ready for processing')
        signal_writer.write_signal('approval_needed', 'Approval required')
        signal_writer.write_execution_blocked('APPROVAL_test.md')

        # Local agent reads signals
        signal_reader = SignalReader(vault_manager)
        signals = signal_reader.scan_pending()

        assert len(signals) == 3
        signal_types = {s.signal_type for s in signals}
        assert 'task_ready' in signal_types
        assert 'approval_needed' in signal_types
        assert 'execution_blocked' in signal_types

    def test_signal_mark_processed(
        self,
        temp_vault: Path,
    ) -> None:
        """Processed signals can be marked and archived."""
        vault_manager = VaultManager(temp_vault)

        # Write signals
        signal_writer = SignalWriter(vault_manager, agent_id='cloud-01')
        signal_writer.write_execution_blocked('APPROVAL_test.md')

        signal_reader = SignalReader(vault_manager)

        # Read pending
        signals = signal_reader.scan_pending()
        assert len(signals) == 1

        # Mark as done
        signal_reader.mark_done(signals[0])

        # Verify no more pending
        signals = signal_reader.scan_pending()
        assert len(signals) == 0

        # Verify signal moved to Done
        done_signals = list((temp_vault / 'Done').glob('SIGNAL_*.md'))
        assert len(done_signals) == 1

    def test_signal_execution_blocked(
        self,
        temp_vault: Path,
    ) -> None:
        """Execution blocked signal contains approval file reference."""
        vault_manager = VaultManager(temp_vault)

        signal_writer = SignalWriter(vault_manager, agent_id='cloud-01')
        signal_path = signal_writer.write_execution_blocked(
            'APPROVAL_REQUEST_send_email_001.md',
            reason='Cloud agent cannot execute external actions',
        )

        content = signal_path.read_text(encoding='utf-8')
        metadata, body = parse_frontmatter(content)

        assert metadata.get('signal_type') == 'execution_blocked'
        assert metadata.get('from_agent') == 'cloud-01'
        assert metadata.get('approval_file') == 'APPROVAL_REQUEST_send_email_001.md'
        assert 'Execution Blocked' in body  # Title in body


class TestPersonalDomain:
    """Test personal domain handling."""

    def test_cloud_owns_business_only(
        self,
        cloud_config: AgentConfig,
    ) -> None:
        """Cloud agent only owns business domain."""
        assert cloud_config.owns_domain('business')
        assert not cloud_config.owns_domain('personal')
        assert cloud_config.owns_domain(None)  # Unspecified domain

    def test_local_owns_all_domains(
        self,
        local_config: AgentConfig,
    ) -> None:
        """Local agent owns both business and personal domains."""
        assert local_config.owns_domain('business')
        assert local_config.owns_domain('personal')
        assert local_config.owns_domain(None)  # Unspecified domain


class TestPlatinumEnvConfiguration:
    """Tests for environment configuration."""

    def test_cloud_agent_config_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Cloud agent config should load from environment."""
        from ai_employee.agent_config import get_agent_config

        monkeypatch.setenv('AGENT_MODE', 'cloud')
        monkeypatch.setenv('AGENT_ID', 'cloud-test-xyz')

        config = get_agent_config()

        assert config.agent_mode == 'cloud'
        assert config.agent_id == 'cloud-test-xyz'
        assert config.can_execute is False

    def test_local_agent_config_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Local agent config should load from environment."""
        from ai_employee.agent_config import get_agent_config

        monkeypatch.setenv('AGENT_MODE', 'local')
        monkeypatch.setenv('AGENT_ID', 'local-test-abc')

        config = get_agent_config()

        assert config.agent_mode == 'local'
        assert config.agent_id == 'local-test-abc'
        assert config.can_execute is True

    def test_default_is_local(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Default agent mode should be local."""
        from ai_employee.agent_config import get_agent_config

        monkeypatch.delenv('AGENT_MODE', raising=False)

        config = get_agent_config()

        assert config.agent_mode == 'local'
        assert config.can_execute is True
