"""Agent skills for AI Employee reasoning.

This package contains specialized skills that the AI can use
to perform complex tasks like research, email triage, LinkedIn posting, etc.

Skills implement the AgentSkill protocol with:
    - name: Unique identifier
    - description: Human-readable description
    - can_handle(task_type): Check if skill handles the task type

Available Skills:
    - task_reasoning: General task analysis using Claude
    - research: Multi-step web research using MCP browser tools
    - linkedin_poster: LinkedIn post content generation
    - twitter_poster: Twitter/X post content generation
    - twitter_summary: Twitter activity summarization
    - facebook_poster: Facebook post content generation
    - instagram_poster: Instagram caption generation
    - social_summary: Cross-platform social media summarization
    - ceo_briefing: Executive briefing generation
    - autonomous_loop: Generic Ralph Wiggum loop for autonomous multi-step tasks

Usage:
    >>> from ai_employee.reasoning.skills import list_skills, SKILL_REGISTRY
    >>> skills = list_skills()
    >>> print(skills)
    {'task_reasoning': 'Analyzes general tasks...', 'research': '...', 'linkedin_poster': '...'}
"""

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

__all__ = [
    'SKILL_REGISTRY',
    'AutonomousLoop',
    'CEOBriefingSkill',
    'FacebookPosterSkill',
    'InstagramPosterSkill',
    'LinkedInPosterSkill',
    'ResearchSkill',
    'SocialMediaSummarySkill',
    'TaskReasoningSkill',
    'TwitterPosterSkill',
    'TwitterSummarySkill',
    'WhatsAppReplySkill',
    'list_skills',
]

# Skill registry mapping skill name -> description
SKILL_REGISTRY: dict[str, str] = {
    'task_reasoning': 'Analyzes general tasks and provides structured reasoning using Claude',
    'research': 'Performs multi-step web research using SEARCH/NAVIGATE/FINISH commands',
    'linkedin_poster': 'Generates professional LinkedIn post content using company context and LLM',
    'twitter_poster': 'Generates engaging Twitter/X post content (max 280 chars) using company context and LLM',
    'twitter_summary': 'Generates summaries of Twitter activity for reports and briefings',
    'facebook_poster': 'Generates engaging Facebook post content (100-500 words) using company context and LLM',
    'instagram_poster': 'Generates engaging Instagram captions (50-200 words) with emoji and hashtags',
    'social_summary': 'Generates cross-platform social media summaries for CEO briefings and reports',
    'ceo_briefing': 'Generates weekly CEO briefings with system health, task completion, and financial summaries',
    'autonomous_loop': 'Generic Ralph Wiggum loop for autonomous multi-step task completion',
    'whatsapp_reply': 'Generates concise WhatsApp reply messages using personal and company context',
}


def list_skills() -> dict[str, str]:
    """Return a copy of the skill registry.

    Returns:
        Dict mapping skill names to descriptions.
    """
    return SKILL_REGISTRY.copy()
