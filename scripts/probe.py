#!/usr/bin/env python3
"""Probe: measure exit IP and whether CT State portal loads (not 403)."""
import json, os, urllib.request
from playwright.sync_api import sync_playwright

os.makedirs("artifacts", exist_ok=True)
result = {}
try:
    result["exit_ip"] = urllib.request.urlopen("https://api.ipify.org", timeout=30).read().decode().strip()
except Exception as e:
    result["exit_ip"] = f"ERROR {e}"
try:
    geo = json.load(urllib.request.urlopen(f"https://ipapi.co/{result['exit_ip']}/json/", timeout=30))
    result["geo"] = {k: geo.get(k) for k in ("city", "region", "country_name", "org")}
except Exception as e:
    result["geo"] = f"ERROR {e}"

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1400, "height": 1000})
    resp = page.goto("https://ctstate.elluciancrmrecruit.com/Apply/Account/Login?ReturnUrl=%2fapply",
                     timeout=90000, wait_until="domcontentloaded")
    page.wait_for_timeout(5000)
    result["ctstate_status"] = resp.status if resp else None
    result["ctstate_title"] = page.title()
    result["ctstate_url"] = page.url
    result["ctstate_text_head"] = page.inner_text("body")[:1000]
    page.screenshot(path="artifacts/ctstate-login.png", full_page=True)
    browser.close()

print(json.dumps(result, indent=2))
with open("artifacts/probe-result.json", "w") as f:
    json.dump(result, f, indent=2)
