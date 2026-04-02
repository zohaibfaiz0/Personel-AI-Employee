"""Browser safety utilities for SSRF protection.

This module provides security utilities for safe web browsing,
protecting against Server-Side Request Forgery (SSRF) attacks
by blocking requests to internal/private network addresses.

Functions:
    is_safe_url: Check if a URL is safe to access
    clean_html: Strip scripts/styles and return clean text
"""

from __future__ import annotations

import ipaddress
import logging
import socket
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Private IP ranges that should be blocked
PRIVATE_NETWORKS: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (
    # Loopback
    ipaddress.IPv4Network('127.0.0.0/8'),
    ipaddress.IPv6Network('::1/128'),
    # Private IPv4 ranges
    ipaddress.IPv4Network('10.0.0.0/8'),
    ipaddress.IPv4Network('172.16.0.0/12'),
    ipaddress.IPv4Network('192.168.0.0/16'),
    # Link-local
    ipaddress.IPv4Network('169.254.0.0/16'),
    ipaddress.IPv6Network('fe80::/10'),
    # Carrier-grade NAT
    ipaddress.IPv4Network('100.64.0.0/10'),
    # Local communications
    ipaddress.IPv4Network('192.0.0.0/24'),
    # Shared address space
    ipaddress.IPv4Network('100.64.0.0/10'),
    # IETF protocol assignments
    ipaddress.IPv4Network('192.0.0.0/24'),
    # TEST-NET-1, TEST-NET-2, TEST-NET-3
    ipaddress.IPv4Network('192.0.2.0/24'),
    ipaddress.IPv4Network('198.51.100.0/24'),
    ipaddress.IPv4Network('203.0.113.0/24'),
)

# Blocked hostnames
BLOCKED_HOSTNAMES: frozenset[str] = frozenset(
    {
        'localhost',
        'localhost.localdomain',
        'local',
        'localhost6',
        'localhost6.localdomain6',
        'ip6-localhost',
        'ip6-loopback',
        'metadata.google.internal',  # GCP metadata
        'metadata',  # Azure metadata
        '169.254.169.254',  # Cloud metadata IP
    }
)


def is_safe_url(url: str) -> bool:
    """Check if a URL is safe to access.

    Blocks requests to:
    - localhost and loopback addresses
    - Private network ranges (RFC 1918)
    - Link-local addresses
    - Cloud metadata endpoints
    - Non-HTTP(S) schemes

    Args:
        url: The URL to validate.

    Returns:
        True if the URL is safe to access, False otherwise.

    Example:
        >>> is_safe_url('https://google.com')
        True
        >>> is_safe_url('http://192.168.1.1')
        False
        >>> is_safe_url('http://localhost:8080')
        False
    """
    if not url:
        logger.warning('Empty URL provided')
        return False

    try:
        parsed = urlparse(url)
    except Exception as e:
        logger.warning('Failed to parse URL %s: %s', url, e)
        return False

    # Check scheme - only allow http and https
    if parsed.scheme not in ('http', 'https'):
        logger.warning('Blocked URL with disallowed scheme: %s', parsed.scheme)
        return False

    # Get hostname
    hostname = parsed.hostname
    if not hostname:
        logger.warning('URL has no hostname: %s', url)
        return False

    # Check blocked hostnames (case-insensitive)
    if hostname.lower() in BLOCKED_HOSTNAMES:
        logger.warning('Blocked URL with hostname: %s', hostname)
        return False

    # Check for IP address in hostname (e.g., 192.168.1.1)
    try:
        # Try to parse as IP address directly
        ip = ipaddress.ip_address(hostname)
        if _is_private_ip(ip):
            logger.warning('Blocked URL with private IP: %s', hostname)
            return False
        return True
    except ValueError:
        # Not an IP address, continue with DNS resolution check
        pass

    # Resolve hostname to IP and check
    try:
        # Get all IP addresses for the hostname
        addr_info = socket.getaddrinfo(
            hostname,
            parsed.port or (443 if parsed.scheme == 'https' else 80),
        )

        for _family, _socktype, _proto, _canonname, sockaddr in addr_info:
            ip_str = sockaddr[0]
            try:
                ip = ipaddress.ip_address(ip_str)
                if _is_private_ip(ip):
                    logger.warning(
                        'Blocked URL %s - resolves to private IP: %s',
                        hostname,
                        ip_str,
                    )
                    return False
            except ValueError:
                logger.warning('Could not parse IP address: %s', ip_str)
                return False
    except socket.gaierror as e:
        # DNS resolution failed - block it
        logger.warning('DNS resolution failed for %s: %s', hostname, e)
        return False
    except socket.herror as e:
        logger.warning('Host error for %s: %s', hostname, e)
        return False
    except Exception as e:
        logger.warning('Unexpected error resolving %s: %s', hostname, e)
        return False

    return True


def _is_private_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Check if an IP address is in a private network range.

    Args:
        ip: The IP address to check.

    Returns:
        True if the IP is private/internal, False otherwise.
    """
    return any(ip in network for network in PRIVATE_NETWORKS)


def clean_html(html: str, max_length: int = 2000) -> str:
    """Clean HTML content by removing scripts, styles, and extracting text.

    This function strips potentially dangerous or irrelevant content
    and returns clean, readable text suitable for processing.

    Args:
        html: The raw HTML content.
        max_length: Maximum length of returned text (default 2000 chars).

    Returns:
        Cleaned text content, truncated to max_length.

    Note:
        Requires BeautifulSoup4 (bs4) to be installed.

    Example:
        >>> html = '<html><script>alert("xss")</script><p>Hello</p></html>'
        >>> clean_html(html)
        'Hello'
    """
    if not html:
        return ''

    try:
        from bs4 import BeautifulSoup  # type: ignore[import-untyped]
    except ImportError:
        logger.error('BeautifulSoup4 not installed, returning raw HTML (unsafe)')
        return html[:max_length]

    try:
        soup = BeautifulSoup(html, 'html.parser')

        # Remove script and style elements
        for element in soup.find_all(['script', 'style', 'noscript', 'iframe', 'object', 'embed']):
            element.decompose()

        # Remove comments
        from bs4 import Comment  # type: ignore[import-untyped]

        for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
            comment.extract()

        # Get text content
        text = soup.get_text(separator=' ', strip=True)

        # Normalize whitespace
        import re

        text = re.sub(r'\s+', ' ', text)

        # Truncate if needed
        if len(text) > max_length:
            text = text[:max_length].rsplit(' ', 1)[0] + '...'

        return text.strip()

    except Exception as e:
        logger.error('Failed to clean HTML: %s', e)
        return html[:max_length] if html else ''


def extract_title(html: str) -> str:
    """Extract the title from HTML content.

    Args:
        html: The raw HTML content.

    Returns:
        The page title, or 'Untitled' if not found.
    """
    if not html:
        return 'Untitled'

    try:
        from bs4 import BeautifulSoup  # type: ignore[import-untyped]

        soup = BeautifulSoup(html, 'html.parser')
        title_tag = soup.find('title')
        if title_tag and title_tag.string:
            return title_tag.string.strip()[:200]
        return 'Untitled'
    except Exception:
        return 'Untitled'
