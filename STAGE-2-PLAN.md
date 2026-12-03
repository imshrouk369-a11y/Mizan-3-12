# Mizan stage two: accounts, family sharing, AI assistant, sync

Nothing in this file is built yet. Every feature here needs a server, and a server costs money each month. Until then the app keeps working fully offline with no account.

## One backend for all four features

Recommended: **Supabase** (hosted Postgres database, email sign-in, server functions).

| What | Supabase part |
|---|---|
| Email account (5) | Supabase Auth with a one-time email code or a magic link, so there is no password to forget |
| Family sharing (6) | Tables for households, members and invitations, with row-level security so each person sees only their own household |
| AI assistant (7) | One server function that calls an AI model, so the API key never sits inside the app |
| Backup, sync, Pro-code recovery (8) | A table holding each user's data, plus a table of the license codes they have activated |

Cost, as listed on supabase.com in late 2026: the Free plan covers testing, but free projects pause after a week without use. A live app needs **Pro at $25 a month**, which includes 100,000 monthly active users and daily backups. AI messages are billed separately by the AI provider for each message, so the assistant should be Pro-only with a daily message limit.

## How each feature would work

**5. Optional email account.** A gentle card on Home after about two weeks of use ("Keep your data safe if you lose your phone"), which can be dismissed for good. Sign-in uses only an email and a 6-digit code. Everything keeps working without an account.

**8. Backup, sync and Pro-code recovery** (comes with the account). The app uploads the same data it already saves on the phone after changes, and downloads it on a new phone. Conflicts: the newest change to each month's plan or payment wins. Activated Pro codes are stored with the account, so a new phone gets Pro back after sign-in. Optional end-to-end encryption, with the app-lock passcode as the key, could come later.

**6. Family budget by invitation.** The owner creates a household and shares an invite link or code. Members see one shared plan and payment list, and each payment shows who logged it. Personal budgets stay separate. This needs sync first.

**7. AI assistant chat.** Questions like "Where did most of my money go this month?" or "Help me plan next month". The app sends a short summary (category totals and the plan, with no notes or photos), never the full history, and asks for permission the first time.

## Suggested order

1. Account + backup/sync + Pro-code recovery (5 and 8 together)
2. Family sharing (6)
3. AI assistant (7)

## Decisions needed before building

- Which backend: Supabase (recommended) or another one such as Firebase
- Which AI provider for the assistant, and how many messages a day a Pro user gets
- Whether accounts and sync are free or Pro-only (suggestion: backup is free, family sharing and AI are Pro)
- A privacy policy page, which the account and AI features need before launch
