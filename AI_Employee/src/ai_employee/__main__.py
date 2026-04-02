"""System entry point for the Personal AI Employee.

Initializes all components, registers signal handlers, starts
processing threads, and manages the system lifecycle.

Startup Sequence:
    1. Load environment variables (dotenv)
    2. Setup dual-output logging
    3. Validate vault path and structure
    4. Initialize agent configuration
    5. Initialize all components
    6. Register SIGINT/SIGTERM handlers
    7. Start orchestrator + dashboard threads
    8. Run watchdog on main thread
    9. On signal → graceful shutdown

Usage:
    # Start the system
    python -m ai_employee

    # Or via UV
    uv run python -m ai_employee

Environment Variables:
    VAULT_PATH (required): Path to Obsidian vault
    LOG_LEVEL (optional): Logging level, default INFO
    DRY_RUN (optional): Default true (safe mode)
    SCAN_INTERVAL (optional): Orchestrator cycle seconds, default 10
    DASHBOARD_INTERVAL (optional): Dashboard refresh seconds, default 300
    CHECK_INTERVAL (optional): Watchdog check seconds, default 60
    GMAIL_ENABLED (optional): Enable Gmail watcher, default false
    DROP_FOLDER (optional): Path for file drop watching
    AGENT_MODE (optional): Agent mode - 'cloud' or 'local', default 'local'
    AGENT_ID (optional): Unique agent identifier, auto-generated if not set
"""

import logging
import os
import signal
import sys
import threading
from pathlib import Path
from typing import Any

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.agent_config import get_agent_config
from ai_employee.exceptions import ConfigurationError
from ai_employee.mcp.client import MCPClient
from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.orchestrator.research_handler import ResearchHandler
from ai_employee.orchestrator.shutdown import ShutdownHandler
from ai_employee.orchestrator.watchdog import Watchdog
from ai_employee.reasoning.claude_interface import ClaudeInterface
from ai_employee.reasoning.skills.autonomous_loop import AutonomousLoop
from ai_employee.reasoning.skills.ceo_briefing import CEOBriefingSkill
from ai_employee.reasoning.skills.facebook_poster import FacebookPosterSkill
from ai_employee.reasoning.skills.instagram_poster import InstagramPosterSkill
from ai_employee.reasoning.skills.linkedin_poster import LinkedInPosterSkill
from ai_employee.reasoning.skills.researcher import ResearchSkill
from ai_employee.reasoning.skills.social_summary import SocialMediaSummarySkill
from ai_employee.reasoning.skills.task_reasoning import TaskReasoningSkill
from ai_employee.reasoning.skills.twitter_poster import TwitterPosterSkill
from ai_employee.reasoning.skills.twitter_summary import TwitterSummarySkill
from ai_employee.reasoning.skills.whatsapp_reply import WhatsAppReplySkill
from ai_employee.utils.logging_config import LogWriter, setup_logging
from ai_employee.utils.security import is_dry_run
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.filesystem_watcher import FilesystemWatcher
from ai_employee.watchers.gmail_watcher import GmailWatcher
from ai_employee.watchers.linkedin_watcher import LinkedInWatcher
from ai_employee.watchers.meta_watcher import MetaWatcher
from ai_employee.watchers.twitter_watcher import TwitterWatcher
from ai_employee.watchers.whatsapp_watcher import WhatsAppWatcher


def main() -> int:
    """Start the Personal AI Employee system.

    Initializes all components, starts processing threads,
    and enters the watchdog monitoring loop. Returns exit
    code 0 on clean shutdown, 1 on error.

    Returns:
        Exit code: 0 for success, 1 for error.
    """
    logger = logging.getLogger('ai_employee')
    components: dict[str, Any] = {}

    try:
        # 1. Load configuration
        config = _load_configuration()

        # 2. Setup logging
        setup_logging(level=config.get('log_level', 'INFO'))

        # 3. Get agent configuration
        agent_config = get_agent_config()

        # 4. Print startup banner
        logger.info('=' * 60)
        logger.info('AI Employee — %s Agent', agent_config.agent_mode.upper())
        logger.info('Agent ID: %s', agent_config.agent_id)
        logger.info('Can execute: %s', agent_config.can_execute)
        logger.info('Can approve: %s', agent_config.can_approve)
        logger.info('=' * 60)

        logger.info('Starting Personal AI Employee v0.1.0')
        logger.info('Vault: %s', config['vault_path'])
        logger.info('DRY_RUN: %s', 'true' if is_dry_run() else 'false')

        # 5. Validate and create vault
        vault_path = Path(config['vault_path'])
        vault_manager = VaultManager(vault_path)
        vault_manager.create_structure()
        logger.info('Vault structure validated')

        # 6. Initialize LogWriter
        log_writer = LogWriter(vault_path)

        # 7. Check Claude availability
        claude_interface = ClaudeInterface(vault_manager, log_writer)
        if claude_interface.is_available():
            logger.info('Claude Code: available')
        else:
            logger.warning('Claude Code: not available (reasoning disabled)')

        # 8. Initialize components
        components = _setup_components(
            vault_manager,
            log_writer,
            claude_interface,
            config,
            agent_config,
        )
        logger.info('All components initialized')

        # 9. Register signal handlers
        _register_signal_handlers(components)

        # 10. Start threads
        _start_threads(components, config)
        logger.info(
            'All components started. Press Ctrl+C to stop.',
        )

        # 11. Run watchdog on main thread
        _run_watchdog(components)

        return 0

    except ConfigurationError as e:
        logger.error('Configuration error: %s', e)
        return 1
    except KeyboardInterrupt:
        logger.info('Keyboard interrupt received')
        _shutdown(components, 'KeyboardInterrupt')
        return 0
    except Exception as e:
        logger.error('Fatal error: %s', e)
        try:
            _shutdown(components, f'Fatal error: {e}')
        except Exception:
            logger.error('Shutdown failed after fatal error')
        return 1


def _load_configuration() -> dict[str, Any]:
    """Load configuration from environment variables.

    Loads .env file if present, then reads required and
    optional configuration values.

    Returns:
        Configuration dict with keys:
        - vault_path: str (required)
        - log_level: str (default 'INFO')
        - scan_interval: int (default 10)
        - dashboard_interval: int (default 300)
        - check_interval: int (default 60)
        - gmail_enabled: bool (default False)
        - drop_folder: str | None (default None)
        - agent_mode: str (default 'local')
        - agent_id: str (default '' - auto-generated)

    Raises:
        ConfigurationError: If VAULT_PATH is not set.
    """
    # Try to load dotenv
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    vault_path = os.environ.get('VAULT_PATH')
    if not vault_path:
        raise ConfigurationError(
            'VAULT_PATH environment variable is not set. Set it to your Obsidian vault path.'
        )

    return {
        'vault_path': vault_path,
        'log_level': os.environ.get('LOG_LEVEL', 'INFO'),
        'scan_interval': int(os.environ.get('SCAN_INTERVAL', '10')),
        'dashboard_interval': int(os.environ.get('DASHBOARD_INTERVAL', '300')),
        'check_interval': int(os.environ.get('CHECK_INTERVAL', '60')),
        'gmail_enabled': os.environ.get('GMAIL_ENABLED', 'false').lower() == 'true',
        'drop_folder': os.environ.get('DROP_FOLDER'),
        'web_dashboard_enabled': os.environ.get('WEB_DASHBOARD', 'true').lower() == 'true',
        'web_dashboard_port': int(os.environ.get('WEB_DASHBOARD_PORT', '8501')),
        'agent_mode': os.environ.get('AGENT_MODE', 'local'),
        'agent_id': os.environ.get('AGENT_ID', ''),
        # Vault Git Sync (Platinum Tier)
        'vault_git_sync': os.environ.get('VAULT_GIT_SYNC', 'false').lower() == 'true',
        'vault_git_remote': os.environ.get('VAULT_GIT_REMOTE', ''),
        'vault_git_branch': os.environ.get('VAULT_GIT_BRANCH', 'main'),
        'vault_git_interval': int(os.environ.get('VAULT_GIT_SYNC_INTERVAL', '30')),
    }


def _setup_components(
    vault_manager: VaultManager,
    log_writer: LogWriter,
    claude_interface: ClaudeInterface,
    config: dict[str, Any],
    agent_config: Any | None = None,
) -> dict[str, Any]:
    """Initialize all system components.

    Args:
        vault_manager: VaultManager instance.
        log_writer: LogWriter instance.
        claude_interface: ClaudeInterface instance.
        config: Configuration dict from _load_configuration().
        agent_config: Optional AgentConfig for agent-aware execution.

    Returns:
        Dict of component name → component instance.
    """
    logger = logging.getLogger('ai_employee')

    approval_handler = ApprovalHandler(vault_manager, log_writer)
    action_executor = ActionExecutor(
        vault_manager,
        log_writer,
        agent_config=agent_config,
    )

    # =========================================================================
    # Create dedicated MCP clients for each server type
    # These are SEPARATE from ActionExecutor's internal MCP client cache.
    # Skills and watchers need direct access to MCP clients to call tools
    # by name (e.g., 'get_mentions', 'search', 'navigate') without the
    # ActionExecutor's server type prefix routing.
    # =========================================================================

    # Check if MCP clients should be disabled (for testing)
    mcp_disabled = os.environ.get('DISABLE_MCP_CLIENTS', 'false').lower() == 'true'

    # Browser MCP client for ResearchSkill (search, navigate)
    browser_mcp_client = None
    if not mcp_disabled:
        try:
            browser_mcp_client = MCPClient(
                command=[sys.executable, '-m', 'ai_employee.mcp.servers.browser_server'],
                timeout=30,
            )
            browser_mcp_client.initialize()
            logger.info('Browser MCP client initialized')
        except Exception as e:
            logger.warning('Failed to initialize browser MCP client: %s', e)
            browser_mcp_client = None

    # Twitter MCP client for TwitterWatcher, TwitterSummarySkill, SocialMediaSummarySkill
    twitter_mcp_client = None
    twitter_enabled = os.environ.get(
        'TWITTER_MOCK_MODE', 'true'
    ).lower() == 'true' or os.environ.get('TWITTER_BEARER_TOKEN')
    if twitter_enabled and not mcp_disabled:
        try:
            twitter_mcp_client = MCPClient(
                command=[sys.executable, '-m', 'ai_employee.mcp.servers.twitter_server'],
                timeout=30,
            )
            twitter_mcp_client.initialize()
            logger.info('Twitter MCP client initialized')
        except Exception as e:
            logger.warning('Failed to initialize Twitter MCP client: %s', e)
            twitter_mcp_client = None

    # Meta MCP client for MetaWatcher, SocialMediaSummarySkill
    meta_mcp_client = None
    meta_enabled = os.environ.get('META_MOCK_MODE', 'true').lower() == 'true' or os.environ.get(
        'META_PAGE_ACCESS_TOKEN'
    )
    if meta_enabled and not mcp_disabled:
        try:
            meta_mcp_client = MCPClient(
                command=[sys.executable, '-m', 'ai_employee.mcp.servers.meta_server'],
                timeout=30,
            )
            meta_mcp_client.initialize()
            logger.info('Meta MCP client initialized')
        except Exception as e:
            logger.warning('Failed to initialize Meta MCP client: %s', e)
            meta_mcp_client = None

    # Odoo MCP client for CEOBriefingSkill
    odoo_mcp_client = None
    odoo_enabled = os.environ.get('ODOO_MOCK_MODE', 'true').lower() == 'true' or os.environ.get(
        'ODOO_URL'
    )
    if odoo_enabled and not mcp_disabled:
        try:
            odoo_mcp_client = MCPClient(
                command=[sys.executable, '-m', 'ai_employee.mcp.servers.odoo_server'],
                timeout=30,
            )
            odoo_mcp_client.initialize()
            logger.info('Odoo MCP client initialized')
        except Exception as e:
            logger.warning('Failed to initialize Odoo MCP client: %s', e)
            odoo_mcp_client = None

    # LinkedIn MCP client for SocialMediaSummarySkill
    linkedin_mcp_client = None
    linkedin_enabled = os.environ.get(
        'LINKEDIN_MOCK_MODE', 'true'
    ).lower() == 'true' or os.environ.get('LINKEDIN_ACCESS_TOKEN')
    if linkedin_enabled and not mcp_disabled:
        try:
            linkedin_mcp_client = MCPClient(
                command=[sys.executable, '-m', 'ai_employee.mcp.servers.linkedin_server'],
                timeout=30,
            )
            linkedin_mcp_client.initialize()
            logger.info('LinkedIn MCP client initialized')
        except Exception as e:
            logger.warning('Failed to initialize LinkedIn MCP client: %s', e)
            linkedin_mcp_client = None

    # WhatsApp MCP client for WhatsAppReplySkill and WhatsAppWatcher
    # ONLY for local agent (cloud agent does not handle WhatsApp)
    whatsapp_mcp_client = None
    whatsapp_enabled = os.environ.get(
        'WHATSAPP_MOCK_MODE', 'true'
    ).lower() == 'true' or os.environ.get('WHATSAPP_ACCESS_TOKEN')
    if (
        whatsapp_enabled
        and not mcp_disabled
        and agent_config is not None
        and agent_config.can_execute
    ):
        try:
            whatsapp_mcp_client = MCPClient(
                command=[sys.executable, '-m', 'ai_employee.mcp.servers.whatsapp_server'],
                timeout=30,
            )
            whatsapp_mcp_client.initialize()
            logger.info('WhatsApp MCP client initialized (local agent)')
        except Exception as e:
            logger.warning('Failed to initialize WhatsApp MCP client: %s', e)
            whatsapp_mcp_client = None

    # =========================================================================
    # Create skills with dedicated MCP clients (NOT action_executor)
    # =========================================================================

    # Create research skill (requires browser MCP client for search/navigate)
    research_skill = ResearchSkill(
        mcp_client=browser_mcp_client,  # Direct browser MCP client
        llm_interface=claude_interface,
    )

    # Create autonomous loop for multi-step research (Ralph Wiggum pattern)
    autonomous_loop = AutonomousLoop(
        skill=research_skill,
        llm_interface=claude_interface,
        max_steps_per_invocation=5,
    )

    research_handler = ResearchHandler(
        vault_manager,
        research_skill,
        log_writer,
        autonomous_loop=autonomous_loop,
    )

    # Create LinkedIn poster skill (requires LLM interface and vault manager)
    linkedin_skill = LinkedInPosterSkill(
        llm_interface=claude_interface,
        vault_manager=vault_manager,
    )

    # Create Twitter poster skill (requires LLM interface and vault manager)
    twitter_skill = TwitterPosterSkill(
        llm_interface=claude_interface,
        vault_manager=vault_manager,
    )

    # Create Facebook poster skill (requires LLM interface and vault manager)
    facebook_skill = FacebookPosterSkill(
        llm_interface=claude_interface,
        vault_manager=vault_manager,
    )

    # Create Instagram poster skill (requires LLM interface and vault manager)
    instagram_skill = InstagramPosterSkill(
        llm_interface=claude_interface,
        vault_manager=vault_manager,
    )

    # Create WhatsApp reply skill (LOCAL agent only)
    # Cloud agent does not handle WhatsApp - generates drafts only
    whatsapp_skill = None
    if agent_config is not None and agent_config.can_execute:
        whatsapp_skill = WhatsAppReplySkill(
            llm_interface=claude_interface,
            vault_manager=vault_manager,
        )

    # Create task reasoning skill (wraps ClaudeInterface for skill-based routing)
    task_reasoning_skill = TaskReasoningSkill(claude_interface)

    # Create SocialMediaSummarySkill with dedicated MCP clients
    social_summary_skill = SocialMediaSummarySkill(
        llm_interface=claude_interface,
        meta_mcp_client=meta_mcp_client,  # Direct Meta MCP client
        twitter_mcp_client=twitter_mcp_client,  # Direct Twitter MCP client
        linkedin_mcp_client=linkedin_mcp_client,  # Direct LinkedIn MCP client
    )

    # Create CEO briefing skill with dedicated Odoo client
    ceo_briefing_skill = CEOBriefingSkill(
        llm_interface=claude_interface,
        vault_manager=vault_manager,
        log_writer=log_writer,
        odoo_mcp_client=odoo_mcp_client,  # Direct Odoo MCP client
        social_summary_skill=social_summary_skill,
    )

    orchestrator = Orchestrator(
        vault_manager=vault_manager,
        log_writer=log_writer,
        claude_interface=claude_interface,
        approval_handler=approval_handler,
        action_executor=action_executor,
        scan_interval=config.get('scan_interval', 10),
        research_handler=research_handler,
        linkedin_skill=linkedin_skill,
        task_reasoning_skill=task_reasoning_skill,
        ceo_briefing_skill=ceo_briefing_skill,
        twitter_skill=twitter_skill,
        facebook_skill=facebook_skill,
        instagram_skill=instagram_skill,
        whatsapp_skill=whatsapp_skill,
        agent_config=agent_config,
    )

    dashboard = DashboardGenerator(vault_manager, log_writer)
    shutdown_handler = ShutdownHandler(vault_manager, log_writer)

    watchdog = Watchdog(
        vault_manager=vault_manager,
        log_writer=log_writer,
        check_interval=config.get('check_interval', 60),
    )

    # FilesystemWatcher for drop folder (optional)
    filesystem_watcher = None
    drop_folder = config.get('drop_folder')
    if drop_folder:
        filesystem_watcher = FilesystemWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            drop_folder=Path(drop_folder).expanduser(),
            check_interval=1,  # Fast polling for tests
        )

    # GmailWatcher (optional, requires GMAIL_ENABLED=true)
    gmail_watcher = None
    if config.get('gmail_enabled'):
        try:
            gmail_watcher = GmailWatcher(
                vault_manager=vault_manager,
                log_writer=log_writer,
                check_interval=120,
            )
        except Exception as e:
            logger.warning('Failed to initialize GmailWatcher: %s', e)

    # LinkedInWatcher (always instantiated, but uses mock by default)
    linkedin_watcher = LinkedInWatcher(
        vault_manager=vault_manager,
        log_writer=log_writer,
        check_interval=300,
    )

    # TwitterWatcher with dedicated Twitter MCP client
    twitter_watcher = TwitterWatcher(
        vault_manager=vault_manager,
        log_writer=log_writer,
        check_interval=300,
        twitter_mcp_client=twitter_mcp_client,  # Direct Twitter MCP client
    )

    # MetaWatcher with dedicated Meta MCP client
    meta_watcher = MetaWatcher(
        vault_manager=vault_manager,
        log_writer=log_writer,
        check_interval=600,  # 10 min for Meta API rate limits
        meta_mcp_client=meta_mcp_client,  # Direct Meta MCP client
    )

    # WhatsAppWatcher (LOCAL agent only)
    # Cloud agent does not poll for WhatsApp messages
    whatsapp_watcher = None
    if agent_config is not None and agent_config.can_execute:
        whatsapp_watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=300,
            whatsapp_mcp_client=whatsapp_mcp_client,
        )

    # TwitterSummarySkill with dedicated Twitter MCP client
    twitter_summary_skill = TwitterSummarySkill(
        llm_interface=claude_interface,
        twitter_mcp_client=twitter_mcp_client,  # Direct Twitter MCP client
    )

    # Web Dashboard (optional, for browser-based UI)
    dashboard_server = None
    if config.get('web_dashboard_enabled', True):
        try:
            from ai_employee.web.server import DashboardServer

            dashboard_server = DashboardServer(
                vault_manager=vault_manager,
                log_writer=log_writer,
                port=config.get('web_dashboard_port', 8501),
            )
            logger.info('Web dashboard initialized')
        except Exception as e:
            logger.warning('Failed to initialize web dashboard: %s', e)
            dashboard_server = None

    # Git Vault Sync (Platinum Tier)
    git_sync = None
    if config.get('vault_git_sync', False) and agent_config is not None:
        try:
            from ai_employee.sync.git_sync import GitVaultSync

            git_sync = GitVaultSync(
                vault_path=vault_manager.vault_path,
                agent_id=agent_config.agent_id,
                branch=config.get('vault_git_branch', 'main'),
                sync_interval=config.get('vault_git_interval', 30),
            )
            git_sync.init_repo()

            # Set remote if provided
            remote = config.get('vault_git_remote', '')
            if remote and not git_sync.has_remote:
                import subprocess

                try:
                    subprocess.run(
                        ['git', 'remote', 'add', 'origin', remote],
                        cwd=str(vault_manager.vault_path),
                        check=True,
                        capture_output=True,
                    )
                    logger.info('Added git remote: %s', remote)
                except subprocess.CalledProcessError as e:
                    logger.warning('Failed to add git remote: %s', e)

            logger.info('Git vault sync initialized')
        except Exception as e:
            logger.warning('Failed to initialize git vault sync: %s', e)
            git_sync = None

    return {
        'vault_manager': vault_manager,
        'log_writer': log_writer,
        'claude_interface': claude_interface,
        'approval_handler': approval_handler,
        'action_executor': action_executor,
        'orchestrator': orchestrator,
        'dashboard': dashboard,
        'shutdown_handler': shutdown_handler,
        'watchdog': watchdog,
        'filesystem_watcher': filesystem_watcher,
        'gmail_watcher': gmail_watcher,
        'linkedin_watcher': linkedin_watcher,
        'twitter_watcher': twitter_watcher,
        'meta_watcher': meta_watcher,
        'whatsapp_watcher': whatsapp_watcher,
        'twitter_summary_skill': twitter_summary_skill,
        'social_summary_skill': social_summary_skill,
        # Web dashboard
        'dashboard_server': dashboard_server,
        # Git vault sync
        'git_sync': git_sync,
        # Dedicated MCP clients for shutdown
        'browser_mcp_client': browser_mcp_client,
        'twitter_mcp_client': twitter_mcp_client,
        'meta_mcp_client': meta_mcp_client,
        'odoo_mcp_client': odoo_mcp_client,
        'linkedin_mcp_client': linkedin_mcp_client,
        'whatsapp_mcp_client': whatsapp_mcp_client,
    }


def _register_signal_handlers(components: dict[str, Any]) -> None:
    """Register SIGINT and SIGTERM signal handlers.

    On signal receipt, stops orchestrator and watchdog,
    then calls ShutdownHandler.

    Note: Signal handlers can only be registered in the main thread.
    If called from a non-main thread (e.g., during tests), this is a no-op.

    Args:
        components: Dict of component instances.
    """
    logger = logging.getLogger('ai_employee')

    # Signal handlers can only be registered in the main thread
    if threading.current_thread() is not threading.main_thread():
        logger.debug('Skipping signal handlers (not in main thread)')
        return

    def signal_handler(signum: int, frame: Any) -> None:
        """Handle shutdown signals."""
        sig_name = signal.Signals(signum).name
        logger.info('Signal received: %s', sig_name)
        _shutdown(components, f'{sig_name} received')

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


def _start_threads(
    components: dict[str, Any],
    config: dict[str, Any],
) -> list[threading.Thread]:
    """Start component threads.

    Launches orchestrator and optional watchers as daemon threads.

    Args:
        components: Dict of component instances.
        config: Configuration dict.

    Returns:
        List of started threads.
    """
    logger = logging.getLogger('ai_employee')
    threads: list[threading.Thread] = []

    # Orchestrator thread
    orch_thread = threading.Thread(
        target=components['orchestrator'].run,
        name='orchestrator',
        daemon=True,
    )
    orch_thread.start()
    threads.append(orch_thread)
    logger.info(
        'Orchestrator started (scan: %ds)',
        config.get('scan_interval', 10),
    )

    # Dashboard refresh thread
    def dashboard_loop() -> None:
        """Periodically refresh dashboard."""
        import time

        interval = config.get('dashboard_interval', 300)
        while True:
            try:
                components['dashboard'].generate()
            except Exception as e:
                logging.getLogger('dashboard').error(
                    'Dashboard refresh failed: %s',
                    e,
                )
            time.sleep(interval)

    dash_thread = threading.Thread(
        target=dashboard_loop,
        name='dashboard',
        daemon=True,
    )
    dash_thread.start()
    threads.append(dash_thread)
    logger.info(
        'Dashboard refresh started (interval: %ds)',
        config.get('dashboard_interval', 300),
    )

    # FilesystemWatcher thread (optional, only if drop_folder configured)
    fs_watcher = components.get('filesystem_watcher')
    if fs_watcher is not None:
        fs_thread = threading.Thread(
            target=fs_watcher.run,
            name='filesystem_watcher',
            daemon=True,
        )
        fs_thread.start()
        threads.append(fs_thread)
        logger.info(
            'FilesystemWatcher started (drop folder: %s)',
            config.get('drop_folder'),
        )

    # GmailWatcher thread (optional, only if gmail_enabled)
    gmail_watcher = components.get('gmail_watcher')
    if gmail_watcher is not None:
        gmail_thread = threading.Thread(
            target=gmail_watcher.run,
            name='gmail_watcher',
            daemon=True,
        )
        gmail_thread.start()
        threads.append(gmail_thread)
        logger.info('GmailWatcher started')

    # LinkedInWatcher thread (always started)
    linkedin_watcher = components.get('linkedin_watcher')
    if linkedin_watcher is not None:
        linkedin_thread = threading.Thread(
            target=linkedin_watcher.run,
            name='linkedin_watcher',
            daemon=True,
        )
        linkedin_thread.start()
        threads.append(linkedin_thread)
        logger.info('LinkedInWatcher started')

    # TwitterWatcher thread (always started)
    twitter_watcher = components.get('twitter_watcher')
    if twitter_watcher is not None:
        twitter_thread = threading.Thread(
            target=twitter_watcher.run,
            name='twitter_watcher',
            daemon=True,
        )
        twitter_thread.start()
        threads.append(twitter_thread)
        logger.info('TwitterWatcher started')

    # MetaWatcher thread (always started)
    meta_watcher = components.get('meta_watcher')
    if meta_watcher is not None:
        meta_thread = threading.Thread(
            target=meta_watcher.run,
            name='meta_watcher',
            daemon=True,
        )
        meta_thread.start()
        threads.append(meta_thread)
        logger.info('MetaWatcher started')

    # WhatsAppWatcher thread (LOCAL agent only)
    whatsapp_watcher = components.get('whatsapp_watcher')
    if whatsapp_watcher is not None:
        whatsapp_thread = threading.Thread(
            target=whatsapp_watcher.run,
            name='whatsapp_watcher',
            daemon=True,
        )
        whatsapp_thread.start()
        threads.append(whatsapp_thread)
        logger.info('WhatsAppWatcher started (local agent)')

    # Web Dashboard thread (optional, for browser-based UI)
    dashboard_server = components.get('dashboard_server')
    if dashboard_server is not None:
        web_thread = threading.Thread(
            target=dashboard_server.run,
            name='web_dashboard',
            daemon=True,
        )
        web_thread.start()
        threads.append(web_thread)
        logger.info(
            'Web dashboard started at http://127.0.0.1:%d',
            config.get('web_dashboard_port', 8501),
        )

    # Git Vault Sync thread (optional, for multi-agent sync)
    git_sync = components.get('git_sync')
    if git_sync is not None:
        git_sync_thread = threading.Thread(
            target=git_sync.run,
            name='git_sync',
            daemon=True,
        )
        git_sync_thread.start()
        threads.append(git_sync_thread)
        logger.info('Git vault sync started')

    return threads


def _run_watchdog(components: dict[str, Any]) -> None:
    """Run the watchdog on the main thread.

    Registers the orchestrator thread with the watchdog
    and starts monitoring.

    Args:
        components: Dict of component instances.
    """
    watchdog = components['watchdog']
    # The watchdog.run() blocks until stop() is called
    watchdog.run()


def _shutdown(
    components: dict[str, Any],
    reason: str = 'Unknown',
) -> None:
    """Execute graceful shutdown of all components.

    Stops orchestrator, watchdog, and calls ShutdownHandler
    to preserve state.

    Args:
        components: Dict of component instances.
        reason: Shutdown reason string.
    """
    logger = logging.getLogger('ai_employee')
    logger.info('Shutting down: %s', reason)

    # Stop orchestrator
    try:
        components['orchestrator'].stop()
    except Exception as e:
        logger.error('Error stopping orchestrator: %s', e)

    # Stop watchdog
    try:
        components['watchdog'].stop()
    except Exception as e:
        logger.error('Error stopping watchdog: %s', e)

    # Stop filesystem watcher (optional)
    fs_watcher = components.get('filesystem_watcher')
    if fs_watcher is not None:
        try:
            fs_watcher.stop()
        except Exception as e:
            logger.error('Error stopping filesystem_watcher: %s', e)

    # Stop gmail watcher (optional)
    gmail_watcher = components.get('gmail_watcher')
    if gmail_watcher is not None:
        try:
            gmail_watcher.stop()
        except Exception as e:
            logger.error('Error stopping gmail_watcher: %s', e)

    # Stop linkedin watcher
    linkedin_watcher = components.get('linkedin_watcher')
    if linkedin_watcher is not None:
        try:
            linkedin_watcher.stop()
        except Exception as e:
            logger.error('Error stopping linkedin_watcher: %s', e)

    # Stop twitter watcher
    twitter_watcher = components.get('twitter_watcher')
    if twitter_watcher is not None:
        try:
            twitter_watcher.stop()
        except Exception as e:
            logger.error('Error stopping twitter_watcher: %s', e)

    # Stop meta watcher
    meta_watcher = components.get('meta_watcher')
    if meta_watcher is not None:
        try:
            meta_watcher.stop()
        except Exception as e:
            logger.error('Error stopping meta_watcher: %s', e)

    # Stop whatsapp watcher
    whatsapp_watcher = components.get('whatsapp_watcher')
    if whatsapp_watcher is not None:
        try:
            whatsapp_watcher.stop()
        except Exception as e:
            logger.error('Error stopping whatsapp_watcher: %s', e)

    # Stop web dashboard
    dashboard_server = components.get('dashboard_server')
    if dashboard_server is not None:
        try:
            dashboard_server.stop()
        except Exception as e:
            logger.error('Error stopping web dashboard: %s', e)

    # Stop git vault sync (does final commit+push)
    git_sync = components.get('git_sync')
    if git_sync is not None:
        try:
            git_sync.stop()
        except Exception as e:
            logger.error('Error stopping git_sync: %s', e)

    # Shutdown dedicated MCP clients (browser, twitter, meta, odoo, linkedin, whatsapp)
    for client_name in [
        'browser_mcp_client',
        'twitter_mcp_client',
        'meta_mcp_client',
        'odoo_mcp_client',
        'linkedin_mcp_client',
        'whatsapp_mcp_client',
    ]:
        client = components.get(client_name)
        if client is not None:
            try:
                client.shutdown()
                logger.info('Shutdown MCP client: %s', client_name)
            except Exception as e:
                logger.warning('Failed to shutdown %s: %s', client_name, e)

    # Shutdown action executor (closes its internal MCP client subprocesses)
    action_executor = components.get('action_executor')
    if action_executor is not None:
        try:
            action_executor.shutdown()
        except Exception as e:
            logger.error('Error shutting down action_executor: %s', e)

    # Preserve state
    try:
        components['shutdown_handler'].handle_shutdown(reason=reason)
    except Exception as e:
        logger.error('Error during shutdown state preservation: %s', e)

    logger.info('Shutdown complete')


if __name__ == '__main__':
    sys.exit(main())
