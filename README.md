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
