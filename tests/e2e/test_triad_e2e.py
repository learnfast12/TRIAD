"""Playwright end-to-end tests verifying the full TRIAD browser + API + DB stack."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def _wait_for_http(url: str, timeout_s: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            r = httpx.get(url, timeout=2.0)
            if r.status_code < 500:
                return
        except Exception:  # noqa: BLE001, S110
            pass
        time.sleep(0.4)
    raise TimeoutError(f"Service at {url} did not become ready within {timeout_s}s.")


def test_e2e_demo_workflow_and_what_if_simulator():
    if _port_open(8000) or _port_open(3000):
        pytest.skip("Ports 8000 or 3000 already in use; stop existing servers to run isolated E2E.")

    tmp_dir = tempfile.mkdtemp(prefix="triad_e2e_")
    db_path = Path(tmp_dir) / "e2e_triad.db"

    backend_env = {
        **os.environ,
        "TRIAD_ENV": "test",
        "DATABASE_URL": f"sqlite+aiosqlite:///{db_path}",
        "TRIAD_LLM_MODE": "demo",
        "TRIAD_ALLOW_GUEST_WORKSPACE": "true",
        "TRIAD_CORS_ORIGINS": "http://localhost:3000,http://127.0.0.1:3000",
        "TRIAD_SECRET_KEY": "e2e-test-secret-key-at-least-32-characters",
    }
    frontend_env = {
        **os.environ,
        "PORT": "3000",
        "HOSTNAME": "127.0.0.1",
    }

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND_DIR),
        env=backend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    frontend_proc = subprocess.Popen(
        ["npm", "run", "start", "--", "--hostname", "127.0.0.1", "--port", "3000"],
        cwd=str(FRONTEND_DIR),
        env=frontend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    try:
        _wait_for_http("http://127.0.0.1:8000/health", timeout_s=25)
        _wait_for_http("http://127.0.0.1:3000/", timeout_s=120)

        os.environ["XDG_DATA_HOME"] = tmp_dir
        os.environ["XDG_CONFIG_HOME"] = tmp_dir

        executable = "/usr/bin/chromium-browser"
        launch_kwargs = {"headless": True, "args": ["--no-sandbox", "--disable-gpu"]}
        if Path(executable).exists():
            launch_kwargs["executable_path"] = executable

        with sync_playwright() as pw:
            browser = pw.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 1366, "height": 900})

            # 1. Landing Page
            page.goto("http://localhost:3000", wait_until="networkidle")
            expect(page.get_by_role("heading", name="Plan intelligently. Challenge assumptions. Validate before execution.")).to_be_visible()
            expect(page.get_by_text("DEMO FIXTURE MODE")).to_be_visible()

            # 2. Trigger Flagship Demo (College Technical Summit, 200 guests, INR 75,000)
            page.get_by_role("button", name="Run Demo: College Tech Summit (200 guests, ₹75k)").click()
            page.wait_for_url("**/events/*", timeout=20000)

            expect(page.get_by_role("heading", name="College Technical Summit 2026")).to_be_visible()
            expect(page.get_by_text("READY WITH WARNINGS")).to_be_visible()
            expect(page.get_by_text("2 / 3 max")).to_be_visible()

            # 3. Verify Devil's Advocate Review Centre shows RESOLVED findings from Cycle 1
            page.get_by_role("tab", name="Devil's Advocate").click()
            expect(page.get_by_text("Devil's Advocate Review Centre")).to_be_visible()
            expect(page.get_by_text("RESOLVED").first).to_be_visible()

            # 4. Verify Budget Intelligence
            page.get_by_role("tab", name="Budget").click()
            expect(page.get_by_text("Attendee Meals & Tea/Coffee Refreshments")).to_be_visible()

            # 5. Verify What-If Simulator increases attendance to 280 -> BLOCKED
            page.get_by_role("tab", name="What-If Lab").click()
            page.get_by_label("Simulated Guests").fill("280")
            page.get_by_role("button", name="Run What-If Simulation").click()
            expect(page.get_by_text("SIMULATION RESULT (NON-MUTATING)")).to_be_visible()
            expect(page.get_by_text("Simulated: 280", exact=True)).to_be_visible()
            expect(page.get_by_text("BLOCKED").first).to_be_visible()

            # 6. Verify Versions & Export Centre
            page.get_by_role("tab", name="Versions & Export").click()
            expect(page.get_by_role("button", name="Download PDF Execution Pack")).to_be_visible()
            expect(page.get_by_role("button", name="Download CSV Bundle")).to_be_visible()

            browser.close()
    finally:
        frontend_proc.terminate()
        backend_proc.terminate()
        try:
            frontend_proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            frontend_proc.kill()
        try:
            backend_proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            backend_proc.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)
