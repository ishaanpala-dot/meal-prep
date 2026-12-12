#!/usr/bin/env python3
import json, sys
from datetime import datetime, timezone
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"refresh-status.json"
outcome=sys.argv[1] if len(sys.argv)>1 else "failure"
job=sys.argv[2] if len(sys.argv)>2 else "failure"
previous={}
if p.exists():
    try: previous=json.loads(p.read_text(encoding="utf-8"))
    except Exception: pass
data={
 "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
 "last_run_success": outcome=="success" and job=="success",
 "warning": None if outcome=="success" and job=="success" else
   "Price refresh unsuccessful. Displaying prices from the last successful refresh; no prices were overwritten.",
 "last_successful_refresh": previous.get("last_successful_refresh")
}
# preserve the timestamp supplied by successful prices.json on success
prices=Path(__file__).resolve().parents[1]/"prices.json"
try:
    data["last_successful_refresh"]=json.loads(prices.read_text(encoding="utf-8")).get("last_successful_refresh") or data["last_successful_refresh"]
except Exception: pass
p.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
