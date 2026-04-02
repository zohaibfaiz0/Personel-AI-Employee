"""Live system test for AI Employee with real services."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

print('=== .env Contents (redacted) ===\n')

env_file = Path('.env')
for line in env_file.read_text().split('\n'):
    line = line.strip()
    if not line or line.startswith('#'):
        continue
    if '=' in line:
        key, _, val = line.partition('=')
        key = key.strip()
        if any(s in key.upper() for s in ['PASSWORD', 'SECRET', 'TOKEN', 'KEY']):
            print(f'{key}=***')
        else:
            print(f'{key}={val.strip()}')

print('\n=== Service Status ===\n')

checks = {
    'GMAIL_ENABLED': 'true',
    'ODOO_MOCK_MODE': 'false',
    'TWITTER_MOCK_MODE': 'false',
    'META_MOCK_MODE': 'false',
    'DRY_RUN': None,
}

for var, expected in checks.items():
    val = os.environ.get(var, '(not set)')
    if expected is None:
        status = '✅'
    elif val.lower() == expected:
        status = '✅'
    else:
        status = '⚠️'
    print(f'  {status} {var}={val}')
