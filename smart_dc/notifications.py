"""Optional at-least-once webhook delivery from a durable outbox."""
import json
import logging
import os
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from .storage import utcnow

log = logging.getLogger(__name__)


def dispatch(store):
    url = os.getenv("SMART_DC_WEBHOOK_URL")
    if not url:
        return
    if urlparse(url).scheme != "https":
        raise ValueError("Webhook must use HTTPS")
    with store.connect() as db:
        rows = db.execute("SELECT * FROM notifications WHERE sent IS NULL AND next_attempt<=? ORDER BY id LIMIT 10", (utcnow(),)).fetchall()
    for row in rows:
        try:
            headers = {"Content-Type": "application/json", "Idempotency-Key": str(row["event_id"])}
            if os.getenv("SMART_DC_WEBHOOK_TOKEN"):
                headers["Authorization"] = "Bearer " + os.environ["SMART_DC_WEBHOOK_TOKEN"]
            request = Request(url, data=row["payload"].encode(), headers=headers, method="POST")
            with urlopen(request, timeout=5) as response:
                if response.status >= 300:
                    raise ValueError("Non-success webhook response")
            with store.connect() as db:
                db.execute("UPDATE notifications SET sent=?,error=NULL WHERE id=?", (utcnow(), row["id"]))
        except Exception as exc:
            # Keep delivery status but never log response bodies, URLs or tokens.
            with store.connect() as db:
                attempts = row["attempts"] + 1
                db.execute("UPDATE notifications SET attempts=?,next_attempt=?,error=? WHERE id=?",
                           (attempts, utcnow() + min(3600, 2 ** min(attempts, 10)), type(exc).__name__, row["id"]))
            log.warning("Notification %s pending retry (%s)", row["id"], type(exc).__name__)
