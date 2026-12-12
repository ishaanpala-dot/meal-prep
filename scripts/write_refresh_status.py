#!/usr/bin/env python3
import json, sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[1]
status_file = root / "refresh-status.json"
prices_file = root / "prices.json"
outcome = sys.argv[1] if len(sys.argv) > 1 else "failure"
job = sys.argv[2] if len(sys.argv) > 2 else "failure"

previous = {}
if status_file.exists():
    try:
        previous = json.loads(status_file.read_text(encoding="utf-8"))
    except Exception:
        pass

try:
    prices = json.loads(prices_file.read_text(encoding="utf-8"))
except Exception:
    prices = {}

both_stores_refreshed = outcome == "success" and job == "success" and prices.get("status") == "live"
partial_refresh = outcome == "success" and job == "success" and prices.get("status") == "partial"

if both_stores_refreshed:
    warning = None
elif partial_refresh:
    warning = prices.get("note") or "Only some retailer prices could be refreshed. Prices from unsuccessful retailers were kept from the previous successful refresh."
else:
    warning = "Price refresh unsuccessful. Displaying prices from the last successful refresh; no prices were overwritten."

data = {
    "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "last_run_success": both_stores_refreshed,
    "warning": warning,
    "last_successful_refresh": prices.get("last_successful_refresh") or previous.get("last_successful_refresh")
}
status_file.write_text(json.dumps(data, indent=2) + "\\n", encoding="utf-8")
