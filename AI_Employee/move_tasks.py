"""Move remaining test tasks to Needs_Action."""
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

vault = Path(os.environ['VAULT_PATH'])
from ai_employee.utils.vault import VaultManager

vm = VaultManager(vault)

tasks = [
    'TASK_live_twitter_001.md',
    'TASK_live_facebook_001.md',
    'TASK_live_instagram_001.md',
]

for task in tasks:
    try:
        vm.move_task(task, 'Inbox', 'Needs_Action')
        print(f'Moved: {task}')
    except Exception as e:
        print(f'Error moving {task}: {e}')

print('\nDone!')
