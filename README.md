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

Safety guardrails:

- `complete` is a **dry run** unless you pass `--confirm`.
- `complete` refuses to target every open task unless you pass an explicit
  filter (`--overdue`, `--id`) or `--all`.
