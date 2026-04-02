"""Research skill for multi-step information gathering.

This module implements the ResearchSkill class that enables the AI
to perform multi-step research tasks. Each call to `step()` performs
one action (SEARCH, NAVIGATE, or FINISH) and updates the research plan.

The skill does NOT run a loop. The Orchestrator is responsible for
calling `step()` repeatedly until the plan is complete.

The skill also implements the LoopableSkill protocol, allowing it
to be driven by AutonomousLoop for the Ralph Wiggum pattern.

Usage:
    >>> from ai_employee.reasoning.skills.researcher import ResearchSkill
    >>> from ai_employee.models.research_plan import ResearchPlan
    >>>
    >>> skill = ResearchSkill(mcp_client, llm_interface)
    >>> plan = ResearchPlan(request='What is SpaceX?')
    >>>
    >>> # Take one step
    >>> plan = skill.step(plan)
    >>> plan.status
    'researching'
    >>>
    >>> # Continue until complete
    >>> while plan.can_continue():
    ...     plan = skill.step(plan)
"""

from __future__ import annotations

import logging
import re
from typing import Any, Protocol

from ai_employee.models.research_plan import ResearchPlan  # noqa: TC001

logger = logging.getLogger(__name__)

# Prompt template for the research LLM
RESEARCH_PROMPT_TEMPLATE = """You are a research assistant. Your job is to gather information to answer a question.

## Question
{request}

## What We Know So Far
{gathered_info}

## Steps Taken
{steps_taken}

## Instructions
Based on what we know, decide the NEXT action. Output EXACTLY ONE of:
- SEARCH "query" - to search for information
- NAVIGATE "url" - to browse a specific URL
- FINISH - if you have enough information to answer

Output ONLY the command, nothing else."""

# Default max characters to include in gathered info summary
MAX_GATHERED_INFO_LENGTH = 3000


class LLMInterface(Protocol):
    """Protocol for LLM interface objects.

    Any object with a `generate(prompt: str) -> str` method
    can be used as the LLM interface.
    """

    def generate(self, prompt: str) -> str:
        """Generate a response from the LLM.

        Args:
            prompt: The prompt to send to the LLM.

        Returns:
            The LLM's response text.
        """
        ...


class MCPClientInterface(Protocol):
    """Protocol for MCP client objects.

    Any object with a `call_tool(name, arguments)` method
    can be used as the MCP client interface.
    """

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on the MCP server.

        Args:
            name: The name of the tool to call.
            arguments: Arguments to pass to the tool.

        Returns:
            The tool's result.
        """
        ...


class ResearchSkill:
    """Skill for performing multi-step research.

    This skill enables the AI to search and browse the web
    to gather information. Each call to `step()` performs
    one action and updates the research plan.

    Attributes:
        mcp_client: Client for calling browser tools.
        llm_interface: Interface for calling the LLM.
        max_gathered_length: Maximum characters to include in gathered info.

    Example:
        >>> skill = ResearchSkill(mcp_client, llm_interface)
        >>> plan = ResearchPlan(request='What is SpaceX?')
        >>> plan = skill.step(plan)
    """

    def __init__(
        self,
        mcp_client: MCPClientInterface | None = None,
        llm_interface: LLMInterface | None = None,
        max_gathered_length: int = MAX_GATHERED_INFO_LENGTH,
    ) -> None:
        """Initialize the research skill.

        Args:
            mcp_client: Client for calling browser MCP tools.
            llm_interface: Interface for calling the LLM for decisions.
            max_gathered_length: Maximum characters to include in gathered info summary.
        """
        self.mcp_client = mcp_client
        self.llm_interface = llm_interface
        self.max_gathered_length = max_gathered_length

        logger.info('ResearchSkill initialized')

    def step(self, plan: ResearchPlan) -> ResearchPlan:
        """Execute one step of the research plan.

        This method:
        1. Builds a prompt with current plan state
        2. Asks the LLM what to do next
        3. Parses the LLM's decision (SEARCH/NAVIGATE/FINISH)
        4. Executes the action via MCP client
        5. Updates the plan with results

        Args:
            plan: The current research plan state.

        Returns:
            Updated research plan after one step.

        Note:
            This method does NOT loop. The caller (Orchestrator)
            is responsible for calling repeatedly until complete.
        """
        if plan.is_complete():
            logger.info('Research plan already complete')
            return plan

        if not plan.can_continue():
            logger.warning('Research plan reached max steps, marking complete')
            plan.mark_complete()
            return plan

        # 1. Build the prompt
        prompt = self._build_prompt(plan)
        logger.debug('Research prompt: %s', prompt[:200])

        # 2. Get LLM decision
        if self.llm_interface is None:
            logger.warning('LLM interface not configured, cannot perform research')
            plan.mark_complete()
            return plan

        try:
            response = self.llm_interface.generate(prompt)
            logger.debug('LLM response: %s', response)
        except Exception as e:
            logger.error('LLM call failed: %s', e)
            plan.mark_complete()
            return plan

        # 3. Parse the decision
        action, target = self._parse_response(response)
        logger.info('Research action: %s %s', action, target)

        # 4. Execute the action
        if action == 'SEARCH':
            result = self._execute_search(target)
            plan.add_step(action, target)
            if result:
                plan.add_finding(result)
        elif action == 'NAVIGATE':
            result = self._execute_navigate(target)
            plan.add_step(action, target)
            if result:
                plan.add_finding(result)
        elif action == 'FINISH':
            plan.add_step(action, 'Research complete')
            plan.mark_complete()
        else:
            logger.warning('Unknown action: %s, defaulting to FINISH', action)
            plan.mark_complete()

        return plan

    def _build_prompt(self, plan: ResearchPlan) -> str:
        """Build the prompt for the LLM.

        Args:
            plan: The current research plan.

        Returns:
            A formatted prompt string.
        """
        # Format gathered info
        if plan.gathered_info:
            gathered = '\n'.join(f'- {info[:200]}' for info in plan.gathered_info[-5:])
            if len(gathered) > self.max_gathered_length:
                gathered = gathered[: self.max_gathered_length] + '...'
        else:
            gathered = 'Nothing gathered yet.'

        # Format steps taken
        if plan.steps_taken:
            steps = '\n'.join(f'{i + 1}. {step}' for i, step in enumerate(plan.steps_taken))
        else:
            steps = 'No steps taken yet.'

        return RESEARCH_PROMPT_TEMPLATE.format(
            request=plan.request,
            gathered_info=gathered,
            steps_taken=steps,
        )

    def _parse_response(self, response: str) -> tuple[str, str]:
        """Parse the LLM response to extract action and target.

        Args:
            response: The LLM's response text.

        Returns:
            Tuple of (action, target). Action is one of SEARCH, NAVIGATE, FINISH.
        """
        response = response.strip()

        # Try to match SEARCH "query"
        search_match = re.match(r'SEARCH\s+["\'](.+?)["\']', response, re.IGNORECASE)
        if search_match:
            return ('SEARCH', search_match.group(1))

        # Try to match NAVIGATE "url"
        navigate_match = re.match(r'NAVIGATE\s+["\'](.+?)["\']', response, re.IGNORECASE)
        if navigate_match:
            return ('NAVIGATE', navigate_match.group(1))

        # Try to match FINISH
        if 'FINISH' in response:
            return ('FINISH', '')

        # Default to search with the response as query
        # Remove any quotes and extra words
        query = response.replace('SEARCH', '').replace('NAVIGATE', '').strip().strip('"\'')
        if query:
            return ('SEARCH', query)

        # Fallback
        return ('FINISH', '')

    def _execute_search(self, query: str) -> str | None:
        """Execute a search via the MCP client.

        Args:
            query: The search query.

        Returns:
            Search results as a string, or None if failed.
        """
        if self.mcp_client is None:
            logger.warning('MCP client not configured, cannot search')
            return None

        try:
            result = self.mcp_client.call_tool('search', {'query': query})

            # Extract text content
            if 'text' in result:
                import json

                try:
                    data = json.loads(result['text'])
                    if 'results' in data:
                        # Format search results
                        snippets = []
                        for item in data['results'][:3]:
                            snippets.append(
                                f'- {item.get("title", "Untitled")}: {item.get("snippet", "")[:100]}'
                            )
                        return f"Search results for '{query}':\n" + '\n'.join(snippets)
                except json.JSONDecodeError:
                    pass
                return result['text']

            return str(result)

        except Exception as e:
            logger.error('Search failed: %s', e)
            return None

    def _execute_navigate(self, url: str) -> str | None:
        """Execute a navigation via the MCP client.

        Args:
            url: The URL to navigate to.

        Returns:
            Page content as a string, or None if failed.
        """
        if self.mcp_client is None:
            logger.warning('MCP client not configured, cannot navigate')
            return None

        try:
            result = self.mcp_client.call_tool('navigate', {'url': url})

            # Extract text content
            if 'text' in result:
                import json

                try:
                    data = json.loads(result['text'])
                    if 'content' in data:
                        title = data.get('title', 'Untitled')
                        content = data['content'][:500]
                        return f'Page: {title}\n\n{content}'
                except json.JSONDecodeError:
                    pass
                return result['text']

            return str(result)

        except Exception as e:
            logger.error('Navigate failed: %s', e)
            return None

    def analyze_state(self, plan: ResearchPlan) -> tuple[str, str]:
        """Analyze the current state and decide next action.

        This is a convenience method that just does the LLM analysis
        without executing the action.

        Args:
            plan: The current research plan.

        Returns:
            Tuple of (action, target) for the recommended next step.
        """
        if self.llm_interface is None:
            logger.warning('LLM interface not configured')
            return 'FINISH', 'No LLM interface'

        prompt = self._build_prompt(plan)
        response = self.llm_interface.generate(prompt)
        return self._parse_response(response)

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'ResearchSkill()'

    # --- LoopableSkill protocol methods ---

    def get_loop_state(self, plan: ResearchPlan) -> str:
        """Return a text summary of current state for the LLM.

        Implements LoopableSkill protocol. Wraps _build_prompt logic.

        Args:
            plan: The current research plan.

        Returns:
            Formatted state string for LLM consumption.
        """
        return self._build_prompt(plan)

    def parse_decision(self, response: str) -> tuple[str, str]:
        """Parse the LLM response into an action and target.

        Implements LoopableSkill protocol. Wraps _parse_response.

        Args:
            response: The LLM's response text.

        Returns:
            Tuple of (action, target).
        """
        return self._parse_response(response)

    def execute_action(self, action: str, target: str, plan: ResearchPlan) -> str | None:
        """Execute one action and return the result.

        Implements LoopableSkill protocol. Executes SEARCH or NAVIGATE
        actions and updates the plan with the step and finding.

        Args:
            action: The action type ('SEARCH', 'NAVIGATE', 'FINISH').
            target: The search query or URL.
            plan: The current research plan.

        Returns:
            Result string from the action, or None if failed.
        """
        if action.upper() == 'SEARCH':
            result = self._execute_search(target)
            plan.add_step(action, target)
            if result:
                plan.add_finding(result)
            return result
        elif action.upper() == 'NAVIGATE':
            result = self._execute_navigate(target)
            plan.add_step(action, target)
            if result:
                plan.add_finding(result)
            return result
        elif action.upper() == 'FINISH':
            plan.add_step(action, 'Research complete')
            plan.mark_complete()
            return None
        else:
            logger.warning('Unknown action: %s', action)
            return None

    def is_complete(self, plan: ResearchPlan) -> bool:
        """Check if the research task is complete.

        Implements LoopableSkill protocol.

        Args:
            plan: The current research plan.

        Returns:
            True if research is complete.
        """
        return plan.is_complete()

    def can_continue(self, plan: ResearchPlan) -> bool:
        """Check if the research can continue.

        Implements LoopableSkill protocol.

        Args:
            plan: The current research plan.

        Returns:
            True if more steps can be taken.
        """
        return plan.can_continue()

    def mark_complete(self, plan: ResearchPlan) -> None:
        """Mark the research as complete.

        Implements LoopableSkill protocol.

        Args:
            plan: The current research plan.
        """
        plan.mark_complete()
