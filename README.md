# Offline LAN Auction Monorepo

Services:
- backend (FastAPI) on :8000
- admin-web (React/Vite static via `serve`) on :3001
- manager-web (React/Vite static via `serve`) on :3002
- db (Postgres) on :5432 with volume `db_data`

## Quickstart
```sh
cp backend/.env.example backend/.env
make up          # build and start
make logs        # follow logs
make down        # stop and remove containers
```

## Notes
- Frontends are built during image build, then served as static assets with no internet needed at runtime.
- Adjust `VITE_API_BASE` in each `.env` to point at the backend inside your LAN.
- Backend tooling:
  - Run migrations: `make migrate`
  - Seed sample data: `make seed`
  - Run backend rule checks: `make test-backend`
- Backend auto-migrates and seeds on container start if the DB is empty. Default credentials are set in `backend/.env` (admin/admin123) and 8 teams (Team1..Team8 with passwords team1..team8).

## Accessing on LAN
- Find the host machine LAN IP (e.g., `hostname -I` on Linux). Others on the same LAN can open:
  - Admin UI: `http://<host-ip>:3001`
  - Manager UI: `http://<host-ip>:3002`
  - API: `http://<host-ip>:8000`
- Ensure firewall allows inbound on ports 3001, 3002, 8000, 5432 (DB typically LAN only).
- Update frontends’ `.env` (`VITE_API_BASE`) if you change backend host/port.

## Troubleshooting LAN binding
- If UIs are not reachable from another device: verify the host IP and firewall; containers bind to `0.0.0.0` by default.
- If migrations/seeds don’t run (empty data): check backend logs for alembic errors; rerun `make migrate` then `make seed`.
- If ports conflict: edit `docker-compose.yml` to map to open host ports.
