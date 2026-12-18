# HSS alpha39 — test only
Upload all extracted files to repository root (main). Do not upload the ZIP itself.
Railway existing HSS test service: set Start Command to `python server.py`, target port 8080, healthcheck `/`. Existing static HTTP server command must be replaced. Set HSS_ADMIN_PASSWORD in Railway Variables to a private password of at least 12 characters; do not commit it. Use synthetic data only. SQLite is ephemeral without a volume. No paid resources required by this package. Business-data authorization and browser acceptance incomplete.
