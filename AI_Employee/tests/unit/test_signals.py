"""Tests for Signal System (Cloud-to-Local communication).

This module tests:
- SignalWriter for creating signal files
- SignalReader for reading signal files
- Signal parsing and validation
"""

from pathlib import Path

import pytest

from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.signals import (
    SIGNAL_TYPES,
    Signal,
    SignalReader,
    SignalWriter,
)
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def temp_vault(tmp_path: Path) -> Path:
    """Create a temporary vault with structure."""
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
    ]:
        (vault / folder).mkdir()
    return vault


class TestSignalTypes:
    """Tests for valid signal types."""

    def test_valid_signal_types(self) -> None:
        """Should have valid signal types defined."""
        assert 'execution_blocked' in SIGNAL_TYPES
        assert 'task_ready' in SIGNAL_TYPES
        assert 'approval_needed' in SIGNAL_TYPES


class TestSignalWriter:
    """Tests for SignalWriter."""

    def test_write_signal_creates_file(
        self,
        temp_vault: Path,
    ) -> None:
        """write_signal should create a file in Updates/."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_signal(
            signal_type='execution_blocked',
            body='Test signal',
            approval_file='APPROVAL_test.md',
        )

        assert path.exists()
        assert path.parent.name == 'Updates'

    def test_write_signal_metadata(
        self,
        temp_vault: Path,
    ) -> None:
        """Signal file should have correct metadata."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_signal(
            signal_type='execution_blocked',
            body='Test signal',
            approval_file='APPROVAL_test.md',
        )

        content = path.read_text(encoding='utf-8')
        metadata, _body = parse_frontmatter(content)

        assert metadata.get('type') == 'signal'
        assert metadata.get('signal_type') == 'execution_blocked'
        assert metadata.get('from_agent') == 'cloud-001'
        assert metadata.get('approval_file') == 'APPROVAL_test.md'
        assert 'created' in metadata

    def test_write_execution_blocked(
        self,
        temp_vault: Path,
    ) -> None:
        """write_execution_blocked should create proper signal."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_execution_blocked(
            approval_file='APPROVAL_send_email.md',
            reason='Cloud agent cannot execute email actions',
        )

        content = path.read_text(encoding='utf-8')
        metadata, body = parse_frontmatter(content)

        assert metadata.get('signal_type') == 'execution_blocked'
        assert metadata.get('approval_file') == 'APPROVAL_send_email.md'
        assert 'Cloud agent cannot execute' in body

    def test_write_task_ready(
        self,
        temp_vault: Path,
    ) -> None:
        """write_task_ready should create proper signal."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_task_ready(
            task_file='TASK_urgent.md',
            task_type='email',
            description='Urgent email task ready for processing',
        )

        content = path.read_text(encoding='utf-8')
        metadata, body = parse_frontmatter(content)

        assert metadata.get('signal_type') == 'task_ready'
        assert 'TASK_urgent.md' in body

    def test_write_approval_needed(
        self,
        temp_vault: Path,
    ) -> None:
        """write_approval_needed should create proper signal."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_approval_needed(
            approval_file='APPROVAL_invoice.md',
            risk_level='high',
            description='High-value invoice requires approval',
        )

        content = path.read_text(encoding='utf-8')
        metadata, body = parse_frontmatter(content)

        assert metadata.get('signal_type') == 'approval_needed'
        assert metadata.get('approval_file') == 'APPROVAL_invoice.md'
        assert 'high' in body.lower()

    def test_write_signal_invalid_type_raises(
        self,
        temp_vault: Path,
    ) -> None:
        """write_signal should raise for invalid type."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')

        with pytest.raises(ValueError, match='Invalid signal type'):
            writer.write_signal(signal_type='invalid_type', body='Test')


class TestSignalReader:
    """Tests for SignalReader."""

    def test_scan_pending_returns_signals(
        self,
        temp_vault: Path,
    ) -> None:
        """scan_pending should return signal objects."""
        vault_manager = VaultManager(temp_vault)

        # Create a signal
        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        writer.write_execution_blocked('APPROVAL_test.md')

        reader = SignalReader(vault_manager)
        signals = reader.scan_pending()

        assert len(signals) == 1
        assert signals[0].signal_type == 'execution_blocked'
        assert signals[0].from_agent == 'cloud-001'

    def test_scan_pending_sorted_by_created(
        self,
        temp_vault: Path,
    ) -> None:
        """scan_pending should return signals sorted by created time."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')

        # Create multiple signals
        import time

        writer.write_execution_blocked('APPROVAL_1.md')
        time.sleep(0.1)
        writer.write_task_ready('TASK_1.md', 'email')
        time.sleep(0.1)
        writer.write_approval_needed('APPROVAL_2.md')

        reader = SignalReader(vault_manager)
        signals = reader.scan_pending()

        assert len(signals) == 3
        # Should be sorted oldest first
        assert signals[0].signal_type == 'execution_blocked'
        assert signals[1].signal_type == 'task_ready'
        assert signals[2].signal_type == 'approval_needed'

    def test_read_signal(
        self,
        temp_vault: Path,
    ) -> None:
        """read_signal should return a specific signal."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_execution_blocked('APPROVAL_test.md')

        reader = SignalReader(vault_manager)
        signal = reader.read_signal(path.name)

        assert signal is not None
        assert signal.signal_type == 'execution_blocked'
        assert signal.filename == path.name

    def test_read_signal_not_found(
        self,
        temp_vault: Path,
    ) -> None:
        """read_signal should return None for missing file."""
        vault_manager = VaultManager(temp_vault)

        reader = SignalReader(vault_manager)
        signal = reader.read_signal('NONEXISTENT.md')

        assert signal is None

    def test_mark_done_moves_file(
        self,
        temp_vault: Path,
    ) -> None:
        """mark_done should move signal to Done/."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_execution_blocked('APPROVAL_test.md')

        reader = SignalReader(vault_manager)
        signals = reader.scan_pending()
        signal = signals[0]

        result = reader.mark_done(signal)

        assert result is True
        assert not path.exists()  # No longer in Updates/
        assert (temp_vault / 'Done' / path.name).exists()

    def test_get_pending_by_type(
        self,
        temp_vault: Path,
    ) -> None:
        """get_pending_by_type should filter signals."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        writer.write_execution_blocked('APPROVAL_1.md')
        writer.write_task_ready('TASK_1.md', 'email')
        writer.write_execution_blocked('APPROVAL_2.md')

        reader = SignalReader(vault_manager)
        blocked = reader.get_pending_by_type('execution_blocked')

        assert len(blocked) == 2
        for signal in blocked:
            assert signal.signal_type == 'execution_blocked'

    def test_get_pending_approvals(
        self,
        temp_vault: Path,
    ) -> None:
        """get_pending_approvals should return approval files from signals."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        writer.write_execution_blocked('APPROVAL_email.md')
        writer.write_task_ready('TASK_1.md', 'email')  # No approval file
        writer.write_approval_needed('APPROVAL_invoice.md')

        reader = SignalReader(vault_manager)
        approvals = reader.get_pending_approvals()

        assert len(approvals) == 2
        assert 'APPROVAL_email.md' in approvals
        assert 'APPROVAL_invoice.md' in approvals


class TestSignal:
    """Tests for Signal dataclass."""

    def test_from_file(
        self,
        temp_vault: Path,
    ) -> None:
        """Signal.from_file should parse a signal file."""
        vault_manager = VaultManager(temp_vault)

        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        path = writer.write_execution_blocked('APPROVAL_test.md')

        signal = Signal.from_file(path)

        assert signal.filename == path.name
        assert signal.signal_type == 'execution_blocked'
        assert signal.from_agent == 'cloud-001'
        assert signal.approval_file == 'APPROVAL_test.md'
        assert signal.path == path

    def test_from_file_invalid_raises(
        self,
        temp_vault: Path,
    ) -> None:
        """Signal.from_file should raise for non-signal file."""
        VaultManager(temp_vault)  # Ensure vault structure exists

        # Create a non-signal file
        from ai_employee.utils.markdown import generate_frontmatter

        metadata = {'type': 'task', 'priority': 'high'}
        content = generate_frontmatter(metadata, 'Task body')
        path = temp_vault / 'Updates' / 'TASK_test.md'
        path.write_text(content, encoding='utf-8')

        with pytest.raises(ValueError, match='Not a signal file'):
            Signal.from_file(path)

    def test_from_file_invalid_type_raises(
        self,
        temp_vault: Path,
    ) -> None:
        """Signal.from_file should raise for invalid signal type."""
        from ai_employee.utils.markdown import generate_frontmatter

        metadata = {
            'type': 'signal',
            'signal_type': 'invalid_type',
            'from_agent': 'test',
            'created': '2025-01-07T12:00:00Z',
        }
        content = generate_frontmatter(metadata, 'Signal body')
        path = temp_vault / 'Updates' / 'SIGNAL_invalid.md'
        path.write_text(content, encoding='utf-8')

        with pytest.raises(ValueError, match='Invalid signal type'):
            Signal.from_file(path)


class TestSignalIntegration:
    """Integration tests for signal flow."""

    def test_cloud_to_local_flow(
        self,
        temp_vault: Path,
    ) -> None:
        """Test complete cloud-to-local signal flow."""
        vault_manager = VaultManager(temp_vault)

        # 1. Cloud agent writes signal
        cloud_writer = SignalWriter(vault_manager, agent_id='cloud-001')
        cloud_writer.write_execution_blocked('APPROVAL_send_email.md')

        # 2. Local agent reads signal
        local_reader = SignalReader(vault_manager)
        signals = local_reader.scan_pending()

        assert len(signals) == 1
        signal = signals[0]

        # 3. Local agent processes signal
        approval_file = signal.approval_file
        assert approval_file == 'APPROVAL_send_email.md'

        # 4. Local agent marks signal as done
        local_reader.mark_done(signal)

        # 5. Signal is moved to Done
        assert len(local_reader.scan_pending()) == 0
        assert (temp_vault / 'Done' / signal.filename).exists()

    def test_multiple_signals_processing(
        self,
        temp_vault: Path,
    ) -> None:
        """Test processing multiple signals."""
        vault_manager = VaultManager(temp_vault)

        # Create multiple signals
        writer = SignalWriter(vault_manager, agent_id='cloud-001')
        writer.write_execution_blocked('APPROVAL_1.md')
        writer.write_execution_blocked('APPROVAL_2.md')
        writer.write_approval_needed('APPROVAL_3.md')

        reader = SignalReader(vault_manager)

        # Process all signals
        signals = reader.scan_pending()
        for signal in signals:
            reader.mark_done(signal)

        # All should be moved to Done
        assert len(reader.scan_pending()) == 0
        done_files = list((temp_vault / 'Done').glob('SIGNAL_*.md'))
        assert len(done_files) == 3
