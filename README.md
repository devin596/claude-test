# claude-test

## Follow Up Boss connection test

A zero-dependency Python script that verifies your Follow Up Boss API key can
authenticate against the FUB REST API.

### 1. Get an API key

In Follow Up Boss (as an account owner/admin): **Admin → API** → copy your key.

### 2. Set it as an environment variable (never commit it)

```bash
# macOS / Linux
export FUB_API_KEY="your_api_key_here"

# Windows (PowerShell)
$env:FUB_API_KEY="your_api_key_here"
```

### 3. Run the test

```bash
python fub_connection_test.py
```

A successful run prints `SUCCESS: authenticated to Follow Up Boss.`

### Notes

- Auth uses HTTP Basic Auth: API key as username, empty password.
- The key is read from `FUB_API_KEY` — it is never hardcoded or committed.
- `.env` files are gitignored.

## Tasks helper (`fub_tasks.py`)

List your open Follow Up Boss tasks and complete them safely. Uses the same
`FUB_API_KEY` env var.

```bash
# List all open tasks (no changes)
python fub_tasks.py list

# List only tasks due today
python fub_tasks.py list --today

# List tasks due on a specific date
python fub_tasks.py list --due 2026-06-16

# List only overdue open tasks
python fub_tasks.py list --overdue

# Preview completing overdue tasks (DRY RUN — default, nothing changes)
python fub_tasks.py complete --overdue

# Actually complete them (requires --confirm)
python fub_tasks.py complete --overdue --confirm

# Complete specific task IDs
python fub_tasks.py complete --id 123 --id 456 --confirm
```

### Rescheduling tasks

Move due dates instead of completing. Same dry-run/`--confirm` safety.

```bash
# Move all of today's tasks to a single date
python fub_tasks.py reschedule --today --to 2026-06-17 --confirm

# Split today's tasks evenly across two days
python fub_tasks.py reschedule --today --spread 2026-06-17 2026-06-18 --confirm

# Push each matched task forward by N days
python fub_tasks.py reschedule --today --by 1 --confirm

# Spread a big backlog N-per-day across weekdays (dates auto-computed from
# your clock, starting tomorrow; weekends skipped)
python fub_tasks.py reschedule --overdue --per-day 40 --weekdays --confirm

# ...or start the spread on a specific date
python fub_tasks.py reschedule --overdue --per-day 40 --weekdays --start 2026-07-13 --confirm
```

Safety guardrails:

- `complete` and `reschedule` are a **dry run** unless you pass `--confirm`.
- They refuse to target every open task unless you pass an explicit
  filter (`--today`, `--due`, `--overdue`, `--id`) or `--all`.
