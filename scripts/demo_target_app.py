"""Controlled local demo target application for testing failure & recovery detection.

Usage:
    python scripts/demo_target_app.py

Endpoints:
    GET  /health         -> Returns HTTP 200 (or 503 / delayed response based on current mode)
    POST /mode/healthy   -> Switch back to normal fast 200 OK
    POST /mode/slow      -> Simulate 2.5s degraded latency
    POST /mode/fail      -> Simulate HTTP 503 outage
    GET  /status         -> View current simulation mode
"""

from __future__ import annotations

import asyncio
import os

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="DevOps Sentinel Demo Target Service")

STATE = {"mode": "healthy", "delay_seconds": 0.0}


@app.get("/health")
async def health():
    if STATE["delay_seconds"] > 0:
        await asyncio.sleep(STATE["delay_seconds"])
    if STATE["mode"] == "fail":
        return JSONResponse(status_code=503, content={"status": "error", "detail": "Simulated outage"})
    return {"status": "ok", "mode": STATE["mode"]}


@app.get("/status")
async def get_status():
    return STATE


@app.post("/mode/healthy")
async def mode_healthy():
    STATE["mode"] = "healthy"
    STATE["delay_seconds"] = 0.0
    return STATE


@app.post("/mode/slow")
async def mode_slow(delay_seconds: float = 2.5):
    STATE["mode"] = "slow"
    STATE["delay_seconds"] = min(max(delay_seconds, 0.1), 15.0)
    return STATE


@app.post("/mode/fail")
async def mode_fail():
    STATE["mode"] = "fail"
    STATE["delay_seconds"] = 0.0
    return STATE


if __name__ == "__main__":
    port = int(os.environ.get("DEMO_APP_PORT", "9001"))
    uvicorn.run(app, host="127.0.0.1", port=port)
