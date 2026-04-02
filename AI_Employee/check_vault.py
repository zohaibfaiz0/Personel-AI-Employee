"""Check vault folder status."""
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

vault = Path(os.environ['VAULT_PATH'])

print('=== VAULT STATUS ===\n')

for folder in ['Inbox', 'Needs_Action', 'Plans', 'Pending_Approval', 'Approved', 'In_Progress', 'Done', 'Rejected']:
    folder_path = vault / folder
    if folder_path.exists():
        files = sorted(folder_path.glob('*.md'))
        print(f'{folder}: {len(files)} files')
        for f in files[:10]:  # Show first 10
            print(f'  - {f.name}')
        if len(files) > 10:
            print(f'  ... and {len(files) - 10} more')
        print()
