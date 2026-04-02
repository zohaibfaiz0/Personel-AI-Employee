"""Inspect Needs_Action folder for our test tasks."""
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

vault = Path(os.environ['VAULT_PATH'])
needs_action = vault / 'Needs_Action'

print('=== NEEDS_ACTION FILES ===\n')

for f in sorted(needs_action.glob('*.md')):
    content = f.read_text(encoding='utf-8')
    lines = content.split('\n')
    
    # Get type from frontmatter
    task_type = 'unknown'
    for line in lines[:10]:
        if line.startswith('type:'):
            task_type = line.split(':', 1)[1].strip()
            break
    
    # Get title
    title = f.name
    for line in lines:
        if line.startswith('# ') and not line.startswith('---'):
            title = line[2:].strip()
            break
    
    print(f'{f.name}')
    print(f'  Type: {task_type}')
    print(f'  Title: {title[:60]}')
    print()
