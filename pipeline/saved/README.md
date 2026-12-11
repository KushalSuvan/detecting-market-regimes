# Showing the dashboard

**Live, full run (open this in the meeting):**
http://localhost:3000/d/pipeline/binance-order-book-pipeline?orgId=1&from=1796053795000&to=now

- `from` is fixed at the moment monitoring started (30 Nov 2026, 21:19:55 IST); `to=now` stretches to the moment you open it.
- Add `&kiosk` to the end of the link for a clean full-screen view (press Esc to leave).
- What to point at: **"Ingestor uptime % over the selected time range"** and the **"Ingestor up"** line.
- Event worth mentioning: 30 Nov 23:32 IST, Binance dropped the WebSocket; the ingestor reconnected 1.25 s later and resynced with fresh snapshots. The process never went down.

**Backup:** `dashboard_2026-12-01_0215.png`, a screenshot taken 01 Dec 02:15 IST, in case the stack isn't reachable.

**Before the meeting:** keep the laptop awake and plugged in; check `docker compose ps` shows 4 services Up.
