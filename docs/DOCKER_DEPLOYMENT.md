# Docker Deployment Preparation

This repository includes a container recipe for the authenticated FastAPI
prototype. It is a deployment foundation only; it does not mean a server has
been purchased, deployed, exposed publicly, or connected to a broker.

## What the container does

- Runs the FastAPI service as an unprivileged user.
- Requires `IPO_HUNTER_API_KEY` to contain at least 32 characters before
  starting.
- Stores the SQLite ledger in a persistent Docker volume.
- Binds port 8000 to host loopback only (`127.0.0.1`).
- Uses a read-only container filesystem except for `/tmp` and the database
  volume.
- Drops Linux capabilities and enables `no-new-privileges`.
- Exposes a health check at `/health`.

## Local smoke test

1. Install Docker Engine and the Compose plugin.
2. Copy `.env.example` to `.env`.
3. Replace the placeholder API key with a unique random secret (at least 32
   characters). Keep `.env` private and out of Git.
4. Start the service:

   ```bash
   docker compose up --build -d
   ```

5. Check health:

   ```bash
   curl --fail http://127.0.0.1:8000/health
   ```

6. Stop the service:

   ```bash
   docker compose down
   ```

The expected health response reports `"broker_connection": "disabled"`.

## Before any remote use

- Put a maintained TLS reverse proxy in front of the service and use a valid
  certificate. The Android app accepts HTTPS URLs only.
- Restrict inbound network access; do not expose port 8000 directly.
- Replace the shared API-key prototype with per-user authentication,
  authorization, key rotation, rate limiting, and audit/alerting.
- Configure encrypted backups and test restore of the persistent database.
- Set resource limits, log retention, monitoring, and incident procedures.
- Review dependency updates and run vulnerability scans.
- Independently validate the IPO data ingestion and reviewer workflow.

## Explicit non-goals

The container does not provide live market data, a scheduler that submits
orders, or a broker adapter. It cannot place, cancel, or retry a live order.
Do not enable live trading or expose the prototype to the public internet.
