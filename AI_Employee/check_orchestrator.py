"""Check for orchestrator issues."""
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

vault = Path(os.environ['VAULT_PATH'])
internal = vault / '.internal'

print('=== Checking Internal Directory ===\n')

# Check for lock files
print('Lock files:')
lock_files = list(internal.glob('*.lock'))
if lock_files:
    for f in lock_files:
        print(f'  {f.name}')
else:
    print('  None')

# Check orchestrator lock
orch_lock = internal / 'orchestrator.lock'
print(f'\nOrchestrator lock exists: {orch_lock.exists()}')

if orch_lock.exists():
    content = orch_lock.read_text()
    print(f'  Content: {content}')

# Check for any recent log files
logs = vault / 'Logs'
print('\n=== Recent Log Files ===')

log_files = sorted(logs.glob('*.jsonl'), key=lambda x: x.stat().st_mtime, reverse=True)[:5]
for f in log_files:
    lines = f.read_text().strip().split('\n')
    print(f'{f.name}: {len(lines)} entries')

# Check screenshots
screenshots = logs / 'screenshots'
if screenshots.exists():
    pngs = sorted(screenshots.glob('*.png'), key=lambda x: x.stat().st_mtime, reverse=True)[:5]
    print(f'\n=== Recent Screenshots ===')
    for p in pngs:
        print(f'  {p.name}')
