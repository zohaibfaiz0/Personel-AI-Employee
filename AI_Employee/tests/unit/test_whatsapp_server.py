"""Tests for WhatsApp MCP Server.

This module tests the WhatsApp MCP server in mock mode,
validating tool definitions and responses.
"""

import pytest

# Mock environment before importing
os_env = {
    'WHATSAPP_MOCK_MODE': 'true',
    'WHATSAPP_ACCESS_TOKEN': 'test_token',
    'WHATSAPP_PHONE_NUMBER_ID': 'test_phone_id',
}


@pytest.fixture(autouse=True)
def mock_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set mock environment variables."""
    for key, value in os_env.items():
        monkeypatch.setenv(key, value)


class TestWhatsAppServerTools:
    """Tests for WhatsApp MCP server tool definitions."""

    def test_list_tools(self, mock_env: None) -> None:
        """Server should list 4 tools."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        # Create server in mock mode
        server = WhatsAppServer(mock_mode=True)

        # Get tools
        tools = server._get_tools()

        assert len(tools) == 4

        tool_names = [t.name for t in tools]
        assert 'send_message' in tool_names
        assert 'get_messages' in tool_names
        assert 'get_contacts' in tool_names
        assert 'send_template' in tool_names

    def test_send_message_tool_schema(self, mock_env: None) -> None:
        """send_message tool should have correct schema."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)
        tools = server._get_tools()

        send_tool = next(t for t in tools if t.name == 'send_message')

        assert 'to' in send_tool.inputSchema.get('properties', {})
        assert 'message' in send_tool.inputSchema.get('properties', {})
        required = send_tool.inputSchema.get('required', [])
        assert 'to' in required
        assert 'message' in required


class TestWhatsAppServerMockResponses:
    """Tests for WhatsApp server mock responses."""

    def test_send_message_mock(self, mock_env: None) -> None:
        """Mock send_message should return success."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        # Call send_message
        result = server._call_tool(
            'send_message',
            {'to': '+1234567890', 'message': 'Hello from test!'},
        )

        assert result['success'] is True
        assert 'message_id' in result
        assert result['to'] == '+1234567890'

    def test_get_messages_mock(self, mock_env: None) -> None:
        """Mock get_messages should return sample messages."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        result = server._call_tool('get_messages', {'limit': 5})

        assert 'messages' in result
        assert len(result['messages']) > 0

        # Verify message structure
        msg = result['messages'][0]
        assert 'from' in msg
        assert 'text' in msg
        assert 'timestamp' in msg

    def test_get_contacts_mock(self, mock_env: None) -> None:
        """Mock get_contacts should return sample contacts."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        result = server._call_tool('get_contacts', {})

        assert 'contacts' in result
        assert len(result['contacts']) > 0

        # Verify contact structure
        contact = result['contacts'][0]
        assert 'name' in contact
        assert 'phone' in contact

    def test_send_template_mock(self, mock_env: None) -> None:
        """Mock send_template should return success."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        result = server._call_tool(
            'send_template',
            {
                'to': '+1234567890',
                'template_name': 'hello_world',
                'language': 'en',
            },
        )

        assert result['success'] is True
        assert 'template_name' in result


class TestWhatsAppServerValidation:
    """Tests for input validation."""

    def test_send_message_missing_to(self, mock_env: None) -> None:
        """send_message should validate 'to' parameter."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        with pytest.raises(ValueError):
            server._call_tool('send_message', {'message': 'Hello'})

    def test_send_message_missing_message(self, mock_env: None) -> None:
        """send_message should validate 'message' parameter."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        with pytest.raises(ValueError):
            server._call_tool('send_message', {'to': '+1234567890'})

    def test_unknown_tool_raises_error(self, mock_env: None) -> None:
        """Unknown tool should raise error."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        with pytest.raises(ValueError):
            server._call_tool('unknown_tool', {})


class TestWhatsAppServerMockData:
    """Tests for mock data generation."""

    def test_mock_messages_contain_business_content(self, mock_env: None) -> None:
        """Mock messages should contain realistic business content."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        result = server._call_tool('get_messages', {'limit': 10})

        messages = result['messages']
        message_texts = [m['text'].lower() for m in messages]

        # At least one message should have business-related content
        business_keywords = ['meeting', 'project', 'deadline', 'report', 'client']
        has_business_content = any(
            any(kw in text for kw in business_keywords) for text in message_texts
        )
        assert has_business_content, 'Mock messages should contain business content'

    def test_mock_contacts_have_names(self, mock_env: None) -> None:
        """Mock contacts should have realistic names."""
        from ai_employee.mcp.servers.whatsapp_server import WhatsAppServer

        server = WhatsAppServer(mock_mode=True)

        result = server._call_tool('get_contacts', {})

        contacts = result['contacts']

        # All contacts should have non-empty names
        for contact in contacts:
            assert contact['name']
            assert len(contact['name']) > 0

        # Phone numbers should have + prefix
        for contact in contacts:
            assert contact['phone'].startswith('+')
