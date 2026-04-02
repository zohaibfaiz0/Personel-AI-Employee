"""Create test task files in vault Inbox."""
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

vault = Path(os.environ['VAULT_PATH'])
inbox = vault / 'Inbox'
inbox.mkdir(parents=True, exist_ok=True)

tasks = {
    'TASK_live_twitter_001.md': '''---
type: twitter_post
created: '2026-03-19T21:00:00Z'
status: pending
priority: medium
source: manual
domain: business
---
# Twitter Post

Generate a tweet about how AI automation helps businesses save time on repetitive tasks. Keep it professional and engaging.
''',
    'TASK_live_facebook_001.md': '''---
type: facebook_post
created: '2026-03-19T21:01:00Z'
status: pending
priority: medium
source: manual
domain: business
---
# Facebook Post

Write a Facebook post about the benefits of local-first AI solutions for small businesses. Include a question to drive engagement.
''',
    'TASK_live_instagram_001.md': '''---
type: instagram_post
created: '2026-03-19T21:02:00Z'
status: pending
priority: medium
source: manual
domain: business
---
# Instagram Post

Create an Instagram caption about innovation in business technology. Make it visual and inspiring with relevant hashtags.
''',
    'TASK_live_email_001.md': '''---
type: email
created: '2026-03-19T21:03:00Z'
status: pending
priority: high
source: manual
domain: business
subject: Test Email Response
---
# Email Task

Draft a professional reply to a client who asked about our AI automation services. The reply should:
- Thank them for their interest
- Briefly describe our offerings
- Suggest scheduling a call

Send to: ghostop83@gmail.com
Subject: RE: AI Automation Services Inquiry
''',
    'TASK_live_ceo_briefing_001.md': '''---
type: ceo_briefing
created: '2026-03-19T21:04:00Z'
status: pending
priority: high
source: manual
domain: business
---
# CEO Briefing Request

Generate the weekly CEO briefing with all available data.
''',
    'TASK_live_invoice_001.md': '''---
type: create_invoice
created: '2026-03-19T21:05:00Z'
status: pending
priority: high
source: manual
domain: business
---
# Create Invoice

## Client
- Company: AI Employee Test Client
- Email: test@example.com

## Lines
1. Consulting Services - 10 hours @ $150/hr = $1,500

## Due Date
April 19, 2026
''',
}

created = []
for name, content in tasks.items():
    filepath = inbox / name
    filepath.write_text(content, encoding='utf-8')
    created.append(name)
    print(f'Created: {name}')

print(f'\nTotal: {len(created)} task files created in {inbox}')
