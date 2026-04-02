"""Image generator for social media posts using Pillow.

Creates branded images for Instagram and other social platforms.
"""

from __future__ import annotations

import logging
import os
import textwrap
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)


def generate_post_image(
    text: str,
    output_path: Path,
    size: tuple[int, int] = (1080, 1080),
) -> Path:
    """Generate a branded image for social media posts.

    Creates a square image (default 1080x1080 for Instagram) with:
    - Gradient background (dark blue to blue)
    - Company name at top
    - Main text content centered
    - Timestamp at bottom

    Args:
        text: The main text content for the image.
        output_path: Path to save the image (should end with .png).
        size: Image dimensions (width, height). Default is 1080x1080.

    Returns:
        Path to the generated image file.
    """
    width, height = size

    # Create image
    img = Image.new('RGB', size, color='#1a1a2e')
    draw = ImageDraw.Draw(img)

    # Draw gradient background
    _draw_gradient(draw, width, height)

    # Get company name from env or default
    company_name = os.environ.get('COMPANY_NAME', 'AI Employee')

    # Try to load a font, fall back to default
    try:
        # Try common font paths
        font_paths = [
            'C:/Windows/Fonts/arial.ttf',
            'C:/Windows/Fonts/segoeui.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            '/System/Library/Fonts/Helvetica.ttc',
        ]
        title_font = None
        main_font = None
        small_font = None

        for font_path in font_paths:
            if Path(font_path).exists():
                title_font = ImageFont.truetype(font_path, 40)
                main_font = ImageFont.truetype(font_path, 36)
                small_font = ImageFont.truetype(font_path, 20)
                break

        if title_font is None:
            # Fall back to default font
            title_font = ImageFont.load_default()
            main_font = ImageFont.load_default()
            small_font = ImageFont.load_default()
    except Exception:
        title_font = ImageFont.load_default()
        main_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    # Draw company name at top
    draw.text(
        (width // 2, 60),
        company_name,
        fill='white',
        font=title_font,
        anchor='mt',
    )

    # Draw horizontal line separator
    draw.line([(50, 110), (width - 50, 110)], fill='#4a4a6a', width=2)

    # Word wrap and center text
    wrapped_text = _wrap_text(text, width - 100, main_font)
    draw.multiline_text(
        (width // 2, height // 2),
        wrapped_text,
        fill='white',
        font=main_font,
        anchor='mm',
        align='center',
        spacing=8,
    )

    # Draw horizontal line separator at bottom
    draw.line([(50, height - 80), (width - 50, height - 80)], fill='#4a4a6a', width=1)

    # Draw timestamp at bottom
    timestamp = datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')
    draw.text(
        (width // 2, height - 40),
        timestamp,
        fill='#888888',
        font=small_font,
        anchor='mm',
    )

    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Save image
    img.save(output_path, 'PNG')
    logger.info('Generated image: %s (%d bytes)', output_path, output_path.stat().st_size)

    return output_path


def _draw_gradient(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    """Draw a vertical gradient on the image.

    Args:
        draw: PIL ImageDraw object.
        width: Image width.
        height: Image height.
    """
    # Gradient colors: dark blue (#1a1a2e) to blue (#0f3460)
    top_color = (26, 26, 46)  # #1a1a2e
    bottom_color = (15, 52, 96)  # #0f3460

    for y in range(height):
        ratio = y / height
        r = int(top_color[0] + (bottom_color[0] - top_color[0]) * ratio)
        g = int(top_color[1] + (bottom_color[1] - top_color[1]) * ratio)
        b = int(top_color[2] + (bottom_color[2] - top_color[2]) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))


def _wrap_text(text: str, max_width: int, font: ImageFont.FreeTypeFont) -> str:
    """Wrap text to fit within a maximum width.

    Args:
        text: The text to wrap.
        max_width: Maximum width in pixels.
        font: Font to use for measuring text width.

    Returns:
        Wrapped text with newlines.
    """
    # Split into words
    words = text.split()

    if not words:
        return text

    lines = []
    current_line = []

    for word in words:
        test_line = ' '.join(current_line + [word])

        # Get the bounding box of the text
        bbox = font.getbbox(test_line)
        line_width = bbox[2] - bbox[0]

        if line_width <= max_width:
            current_line.append(word)
        else:
            # Line is too long, start a new line
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]

    # Add the last line
    if current_line:
        lines.append(' '.join(current_line))

    # Limit to reasonable number of lines
    if len(lines) > 12:
        lines = lines[:12]
        lines[-1] = lines[-1][:30] + '...'

    return '\n'.join(lines)
