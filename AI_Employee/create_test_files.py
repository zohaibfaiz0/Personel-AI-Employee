import os

vault = r'C:\Users\AA\AI_Employee_Vault\Inbox'

# Remove existing files
for f in os.listdir(vault):
    if f.endswith('.md'):
        os.remove(os.path.join(vault, f))
print('Removed old files')

files = {
    'REQUEST_research_ai_automation.md': """---
type: research
created: '2026-03-05T14:00:00Z'
status: pending
priority: medium
source: manual
domain: business
---
# Research Request

## Question

What are the top 5 AI automation trends for businesses in 2026?

## Context

We need this for an upcoming client presentation on digital transformation.

## Desired Output

A summary of key trends with brief explanations of each.
""",
    'TASK_twitter_post_001.md': """---
type: twitter_post
created: '2026-03-05T14:01:00Z'
status: pending
priority: medium
source: scheduler
domain: business
---
# Twitter Post Task

Generate a tweet about our AI automation services. Focus on how local-first AI keeps data secure while boosting productivity.
""",
    'TASK_facebook_post_001.md': """---
type: facebook_post
created: '2026-03-05T14:02:00Z'
status: pending
priority: medium
source: scheduler
domain: business
---
# Facebook Post Task

Generate a Facebook post about a recent case study where we helped a logistics company reduce processing time by 40% using AI automation. Make it engaging and include a call-to-action.
""",
    'TASK_instagram_post_001.md': """---
type: instagram_post
created: '2026-03-05T14:03:00Z'
status: pending
priority: medium
source: scheduler
domain: business
---
# Instagram Post Task

Generate an Instagram caption about our team culture and commitment to open source AI solutions. Keep it visual and engaging with relevant hashtags.
""",
    'TASK_ceo_briefing_001.md': """---
type: ceo_briefing
created: '2026-03-05T14:04:00Z'
status: pending
priority: high
source: scheduler
domain: business
---
# CEO Briefing Request

Generate the weekly CEO briefing covering:
- System health and task completion metrics
- Financial summary from Odoo
- Social media performance across all platforms
- Recommendations for next week
""",
    'TASK_accounting_audit_001.md': """---
type: accounting_audit
created: '2026-03-05T14:05:00Z'
status: pending
priority: high
source: scheduler
domain: business
---
# Weekly Accounting Audit

Review all accounting entries for the past week. Generate a summary of:
- New invoices created
- Outstanding receivables
- Revenue vs expenses
- Any anomalies or items needing attention
""",
    'TASK_personal_reminder_001.md': """---
type: manual
created: '2026-03-05T14:06:00Z'
status: pending
priority: low
source: manual
domain: personal
---
# Personal Reminder

## Task

Study for the AWS Solutions Architect certification exam. Review the following topics:
- VPC networking and subnets
- IAM policies and roles
- S3 storage classes and lifecycle policies

## Due Date

March 15, 2026
""",
    'TASK_create_invoice_001.md': """---
type: create_invoice
created: '2026-03-05T14:07:00Z'
status: pending
priority: high
source: manual
domain: business
---
# Create Invoice

## Client Details

- **Company:** Acme Corporation
- **Contact:** John Smith
- **Email:** john.smith@acme.com

## Invoice Lines

1. AI Automation Consulting - 40 hours @ $150/hour = $6,000
2. Custom Integration Development - 20 hours @ $175/hour = $3,500
3. Cloud Infrastructure Setup - flat fee = $2,000

## Total: $11,500

## Due Date: April 5, 2026
"""
}

for filename, content in files.items():
    filepath = os.path.join(vault, filename)
    with open(filepath, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)
    print(f'Created: {filename}')

# Verify first file has no BOM
with open(os.path.join(vault, 'REQUEST_research_ai_automation.md'), 'rb') as f:
    first_bytes = f.read(10)
    print(f'First 10 bytes: {list(first_bytes)}')
    print(f'First byte is dash (45): {first_bytes[0] == 45}')
