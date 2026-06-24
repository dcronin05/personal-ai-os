# NORAD // Global Topology

NORAD is a real-time, 2D network visualization application built to map incoming web traffic against a global topology of submarine cables and major internet exchange hubs.

It takes inspiration from the aesthetic of the "GitHub Globe" and 1980s war-room monitors, presenting global internet background noise and personal server hits as glowing comets flying across the world.

## Architecture

NORAD is composed of two primary layers:

### Backend (`/backend`)
A Node.js server that aggregates and routes data:
1. **Wikimedia Firehose:** Connects to Wikipedia's live EventStream to capture global IP addresses of real-time encyclopedic edits.
2. **Caddy Socket Logs:** Listens to a local UNIX domain socket or log file to capture personal server traffic hitting your infrastructure.

The backend uses a **Hub-and-Spoke Topology Engine**. It calculates the physical Haversine distance from an origin point to the nearest predefined Global Datacenter Hub, creates a logical path across the ocean to the destination's nearest Hub, and finally to the destination itself.

**To Run:**
```bash
cd backend
npm install
node index.js
```

### Frontend (`/frontend`)
A React + Vite application utilizing **Apache ECharts**.

To maximize rendering performance, it utilizes **Layer Compositing**. Two stacked ECharts instances synchronize their panning and zooming:
- The bottom layer statically renders the 100,000+ coordinates of the global submarine cable network.
- The top layer (transparent) receives socket data from the backend at 10 FPS and draws glowing comets, eliminating DOM diffing lag.

**To Run:**
```bash
cd frontend
npm install
npm run dev
```
