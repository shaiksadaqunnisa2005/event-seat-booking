"""Automatic hold expiry (G2).

TWO independent layers:

1. LAZY EXPIRY (the guarantee). Every seat count and every confirm/cancel decision
   treats an ACTIVE hold with expires_at <= database time as expired. This works
   even if no background job ever runs.

2. SWEEPER (hygiene). Marks overdue holds as EXPIRED so statuses in the database
   are accurate. It never changes availability, because those holds were already
   not counted.

FOR UPDATE SKIP LOCKED: if a confirm/cancel is working on a hold right now, the
sweeper skips that row instead of waiting. It can never block a booking, and it
can never deadlock with one. Skipped rows are caught on the next sweep.
"""
import logging
import threading
import time

from sqlalchemy import text

from ..extensions import db

log = logging.getLogger(__name__)

SWEEP_SQL = text(
    """
    UPDATE holds
       SET status = 'EXPIRED', updated_at = clock_timestamp()
     WHERE id IN (
            SELECT id FROM holds
             WHERE status = 'ACTIVE' AND expires_at <= clock_timestamp()
             ORDER BY id
             LIMIT :batch
               FOR UPDATE SKIP LOCKED
           )
    RETURNING id
    """
)


def expire_overdue_holds(batch_size=1000):
    """Mark overdue ACTIVE holds as EXPIRED. Returns how many were changed."""
    rows = db.session.execute(SWEEP_SQL, {"batch": batch_size}).all()
    db.session.commit()
    return len(rows)


_started = False
_start_lock = threading.Lock()


def _loop(app, interval):
    while True:
        try:
            with app.app_context():
                changed = expire_overdue_holds()
                if changed:
                    log.info("Sweeper expired %s overdue hold(s)", changed)
        except Exception:  # never let the thread die
            log.exception("Hold sweeper failed; will retry")
        time.sleep(interval)


def ensure_sweeper_running(app):
    """Start the background thread once per process, on the first web request.

    (Starting on first request, not at import time, keeps one-off commands such as
    `flask db upgrade` from spawning a sweeper.)  Running one per gunicorn worker is
    safe: the UPDATE is idempotent and SKIP LOCKED stops workers fighting.
    """
    global _started
    if _started or not app.config.get("SWEEPER_ENABLED"):
        return
    with _start_lock:
        if _started:
            return
        _started = True
        threading.Thread(
            target=_loop,
            args=(app, app.config["SWEEPER_INTERVAL_SECONDS"]),
            daemon=True,
            name="hold-sweeper",
        ).start()
