"""Test script for Playwright-based social media posting.

Tests mock mode functionality for Twitter, Facebook, and Instagram.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Set mock mode for all platforms
os.environ['TWITTER_MOCK_MODE'] = 'true'
os.environ['META_MOCK_MODE'] = 'true'
os.environ['DRY_RUN'] = 'false'

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from ai_employee.mcp.servers.twitter_server import TwitterMCPServer
from ai_employee.mcp.servers.meta_server import MetaMCPServer
from ai_employee.utils.image_generator import generate_post_image


def test_twitter_post() -> dict:
    """Test Twitter posting in mock mode."""
    print('\n' + '=' * 60)
    print('TEST: Twitter Posting (Mock Mode)')
    print('=' * 60)

    server = TwitterMCPServer()
    test_tweet = f'Testing AI Employee automation 🤖 [automated test] #{datetime.now().strftime("%H%M%S")}'

    resp = server._call_tool(1, {'name': 'post_tweet', 'arguments': {'text': test_tweet}})

    if 'result' in resp:
        result = json.loads(resp['result']['content'][0]['text'])
        print(f'✅ Tweet posted!')
        print(f'  Tweet ID: {result.get("tweet_id")}')
        print(f'  Text: {test_tweet[:50]}...')
        print(f'  Status: {result.get("status")}')
        return result
    else:
        print(f'❌ Tweet failed: {resp.get("error")}')
        return {}


def test_facebook_post() -> dict:
    """Test Facebook posting in mock mode."""
    print('\n' + '=' * 60)
    print('TEST: Facebook Posting (Mock Mode)')
    print('=' * 60)

    server = MetaMCPServer()
    test_post = f'Testing AI Employee automation 🤖 [automated test] {datetime.now().strftime("%Y-%m-%d %H:%M")}'

    resp = server._call_tool(1, {'name': 'post_facebook', 'arguments': {'message': test_post}})

    if 'result' in resp:
        result = json.loads(resp['result']['content'][0]['text'])
        print(f'✅ Facebook post created!')
        print(f'  Post ID: {result.get("post_id")}')
        print(f'  Message: {test_post[:50]}...')
        print(f'  Status: {result.get("status")}')
        return result
    else:
        print(f'❌ Facebook post failed: {resp.get("error")}')
        return {}


def test_instagram_post() -> dict:
    """Test Instagram posting in mock mode."""
    print('\n' + '=' * 60)
    print('TEST: Instagram Posting (Mock Mode)')
    print('=' * 60)

    # First, generate a test image
    temp_dir = Path('/tmp')
    image_path = temp_dir / f'ai_employee_test_ig_{datetime.now().strftime("%Y%m%d%H%M%S")}.png'

    try:
        generate_post_image(
            text='AI Employee\nAutomated Test Post\n🤖',
            output_path=image_path,
        )
        print(f'✅ Generated test image: {image_path} ({image_path.stat().st_size} bytes)')
    except Exception as e:
        print(f'⚠️ Could not generate image: {e}')
        image_path = temp_dir / 'test_image.png'  # Use any existing image

    server = MetaMCPServer()
    test_caption = f'Testing AI Employee automation 🤖✨ #AIAutomation #TestPost #{datetime.now().strftime("%H%M%S")}'

    resp = server._call_tool(1, {
        'name': 'post_instagram',
        'arguments': {
            'caption': test_caption,
            'image_url': str(image_path),
        }
    })

    if 'result' in resp:
        result = json.loads(resp['result']['content'][0]['text'])
        print(f'✅ Instagram post created!')
        print(f'  Media ID: {result.get("media_id")}')
        print(f'  Caption: {test_caption[:50]}...')
        print(f'  Status: {result.get("status")}')
        return result
    else:
        print(f'❌ Instagram post failed: {resp.get("error")}')
        return {}


def test_image_generator() -> bool:
    """Test the image generator utility."""
    print('\n' + '=' * 60)
    print('TEST: Image Generator')
    print('=' * 60)

    output_path = Path('/tmp') / f'test_image_{datetime.now().strftime("%Y%m%d%H%M%S")}.png'

    try:
        result = generate_post_image(
            text='This is a test post from AI Employee.\nTesting the image generator!',
            output_path=output_path,
        )
        print(f'✅ Image generated: {result}')
        print(f'  Size: {result.stat().st_size} bytes')
        return True
    except Exception as e:
        print(f'❌ Image generation failed: {e}')
        return False


def main():
    """Run all tests."""
    print('\n' + '=' * 60)
    print('AI Employee - Social Media Browser Automation Tests')
    print(f'Time: {datetime.now().isoformat()}')
    print('=' * 60)

    results = {}

    # Test image generator first
    results['image_generator'] = test_image_generator()

    # Test Twitter
    results['twitter'] = test_twitter_post()

    # Test Facebook
    results['facebook'] = test_facebook_post()

    # Test Instagram
    results['instagram'] = test_instagram_post()

    # Summary
    print('\n' + '=' * 60)
    print('TEST SUMMARY')
    print('=' * 60)

    for platform, result in results.items():
        status = '✅ PASS' if result else '❌ FAIL'
        print(f'  {platform}: {status}')

    print('\n')
    return all(results.values())


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
