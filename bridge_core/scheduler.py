"""
M4STCLAW Smart Scheduler v1.0
================================
Natural language → cron jobs. Hinglish fully supported.

Examples:
  "kal subah 9 baje reminder bhejo"
  "har Monday 10 AM pe status check karo"
  "15 minute mein screenshot lo"
  "roz raat 11 baje backup karo"
  "jab battery 20% ho tab alert karo"

2026 Upgrades over M4ST v6:
  - Single-process polling thread
  - Interrupted dispatches require review
  ✅ Missed schedule recovery
  ✅ Persistent storage (schedules.json)
  ✅ Hinglish time parsing (improved)
  - Callbacks run outside the schedule lock
"""

import json
import logging
import os
import re
import tempfile
import threading
import time
from datetime import datetime, timedelta
from typing import Callable, Dict, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
os.makedirs(DATA_DIR, exist_ok=True)
SCHEDULE_FILE = os.path.join(DATA_DIR, "schedules.json")

# ══════════════════════════════════════════════════════════════════════
#  HINGLISH TIME PARSER
# ══════════════════════════════════════════════════════════════════════

# Hinglish → English time word mapping
HINGLISH_MAP = {
    "subah": "morning", "dopahar": "afternoon", "shaam": "evening",
    "raat": "night", "kal": "tomorrow", "aaj": "today",
    "abhi": "now", "parso": "day_after", "minute": "minutes",
    "ghante": "hours", "din": "days", "hafta": "weeks",
    "har": "every", "roz": "daily", "weekly": "weekly",
    "monday": "monday", "tuesday": "tuesday", "wednesday": "wednesday",
    "thursday": "thursday", "friday": "friday", "saturday": "saturday",
    "sunday": "sunday", "somwar": "monday", "mangalwar": "tuesday",
    "budhwar": "wednesday", "guruwar": "thursday", "shukrawar": "friday",
    "shaniwar": "saturday", "raviwar": "sunday",
    "ek": "1", "do": "2", "teen": "3", "char": "4", "paanch": "5",
    "chhe": "6", "saat": "7", "aath": "8", "nau": "9", "das": "10",
    "gyarah": "11", "barah": "12", "tera": "13", "chaudah": "14",
    "pandrah": "15", "bees": "20", "tees": "30",
}

TIME_OF_DAY = {
    "morning": (6, 0), "subah": (6, 0),
    "afternoon": (12, 0), "dopahar": (12, 0),
    "evening": (17, 0), "shaam": (17, 0),
    "night": (21, 0), "raat": (21, 0),
}


def parse_time(text: str) -> Optional[datetime]:
    """
    Parse Hinglish/English time expression → datetime.
    Returns None if can't parse.
    """
    text_lower = text.lower().strip()
    now = datetime.now()

    # "abhi" / "now"
    if re.search(r'\b(abhi|now|turant)\b', text_lower):
        return now + timedelta(seconds=5)

    # "X minute(s) mein" / "in X minutes"
    m = re.search(r'(\d+)\s*(?:minute|min)\w*', text_lower)
    if m:
        return now + timedelta(minutes=int(m.group(1)))

    # "X ghante mein" / "in X hours"
    m = re.search(r'(\d+)\s*(?:ghante|hour)\w*', text_lower)
    if m:
        return now + timedelta(hours=int(m.group(1)))

    # "X second mein"
    m = re.search(r'(\d+)\s*(?:second|sec)\w*', text_lower)
    if m:
        return now + timedelta(seconds=int(m.group(1)))

    # "kal / tomorrow" + optional time
    base_date = now.date()
    if re.search(r'\b(kal|tomorrow)\b', text_lower):
        base_date = (now + timedelta(days=1)).date()
    elif re.search(r'\b(parso|day after)\b', text_lower):
        base_date = (now + timedelta(days=2)).date()

    # Time of day keywords
    hour, minute = None, 0
    for word, (h, m_) in TIME_OF_DAY.items():
        if word in text_lower:
            hour, minute = h, m_
            break

    # Explicit time "HH:MM" or "H baje" or "H AM/PM"
    m = re.search(r'(\d{1,2}):(\d{2})\s*([aApP][mM])?', text_lower)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2))
        ampm = (m.group(3) or "").lower()
        if ampm == "pm" and hour != 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0

    m = re.search(r'(\d{1,2})\s*(?:baje|am|pm|o\'clock)', text_lower)
    if m and hour is None:
        hour = int(m.group(1))
        if "pm" in text_lower and hour != 12:
            hour += 12
        elif "am" in text_lower and hour == 12:
            hour = 0

    if hour is not None:
        dt = datetime.combine(base_date, datetime.min.time()).replace(hour=hour, minute=minute)
        if dt < now:
            dt += timedelta(days=1)
        return dt

    # Weekday parsing
    days = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
            "friday": 4, "saturday": 5, "sunday": 6,
            "somwar": 0, "mangalwar": 1, "budhwar": 2, "guruwar": 3,
            "shukrawar": 4, "shaniwar": 5, "raviwar": 6}
    for day_name, day_num in days.items():
        if day_name in text_lower:
            current_weekday = now.weekday()
            days_ahead = (day_num - current_weekday) % 7
            if days_ahead == 0:
                days_ahead = 7
            target = now + timedelta(days=days_ahead)
            if hour is not None:
                return target.replace(hour=hour, minute=minute, second=0, microsecond=0)
            return target.replace(hour=9, minute=0, second=0, microsecond=0)

    return None


def detect_recurrence(text: str) -> Optional[str]:
    """
    Detect recurring pattern from text.
    Returns: 'daily', 'weekly:monday', 'hourly', 'minutely:15', None
    """
    text_lower = text.lower()
    if re.search(r'\b(roz|daily|har din|every day)\b', text_lower):
        return "daily"
    if re.search(r'\b(weekly|har hafte|every week)\b', text_lower):
        return "weekly"
    if re.search(r'\b(hourly|har ghante)\b', text_lower):
        return "hourly"
    m = re.search(r'har\s+(\d+)\s*minute', text_lower)
    if m:
        return f"minutely:{m.group(1)}"
    m = re.search(r'har\s+(\d+)\s*ghante', text_lower)
    if m:
        return f"hourly:{m.group(1)}"
    # Weekday
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
            "somwar", "mangalwar", "budhwar", "guruwar", "shukrawar", "shaniwar", "raviwar"]
    for day in days:
        if f"har {day}" in text_lower or f"every {day}" in text_lower:
            return f"weekly:{day}"
    return None


# ══════════════════════════════════════════════════════════════════════
#  SCHEDULER ENGINE
# ══════════════════════════════════════════════════════════════════════

class SmartScheduler:
    def __init__(self):
        self._schedules: Dict[str, Dict] = {}
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._callbacks: Dict[str, Callable] = {}
        self._load()

    def _load(self):
        try:
            with open(SCHEDULE_FILE, encoding="utf-8") as f:
                self._schedules = json.load(f)
        except FileNotFoundError:
            self._schedules = {}
        # Unknown outcome after interruption. Never repeat an external
        # effect or route a callback to the bridge after a restart.
        for job in self._schedules.values():
            if job.get("status") == "running":
                job.update(active=False, status="interrupted")

    def _save(self):
        directory = os.path.dirname(os.path.abspath(SCHEDULE_FILE))
        temp = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, delete=False
        )
        try:
            with temp:
                json.dump(self._schedules, temp, indent=2, ensure_ascii=False)
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp.name, SCHEDULE_FILE)
        finally:
            if os.path.exists(temp.name):
                os.unlink(temp.name)

    def _run_loop(self):
        while self._running and self._thread is threading.current_thread():
            with self._lock:
                ids = list(self._schedules)
            for sid in ids:
                if not self._running or self._thread is not threading.current_thread():
                    break
                self._execute(sid)
            time.sleep(10)

    def _execute(self, sid: str):
        with self._lock:
            job = self._schedules.get(sid)
            if not job or not job.get("active", True) or job.get("status") == "running":
                return
            if job.get("next_run", 0) > time.time():
                return
            previous = job.copy()
            job["status"] = "running"
            try:
                self._save()
            except OSError:
                job.clear()
                job.update(previous)
                logging.exception("Cannot persist dispatch for %s, deferring", sid)
                return
            callback = self._callbacks.get(sid)
            task = job.get("task", "")

        status = "succeeded"
        try:
            if callback is not None:
                callback(task)
            elif job.get("requires_callback"):
                status = "missing_callback"
            else:
                import requests
                response = requests.post(
                    "http://localhost:5000/chat",
                    json={"message": task, "task_type": "auto", "save_to_memory": False},
                    timeout=30, allow_redirects=False,
                )
                if not 200 <= response.status_code < 300:
                    status = "failed"
        except Exception:
            status = "failed"

        with self._lock:
            job["status"] = status
            job["last_attempt"] = time.time()
            if status == "succeeded":
                job["last_run"] = job["last_attempt"]
                job["run_count"] = job.get("run_count", 0) + 1
            else:
                job["failure_count"] = job.get("failure_count", 0) + 1
            if job.get("recurrence") and status != "missing_callback":
                job["next_run"] = self._next_run(job["recurrence"])
            else:
                job["active"] = False
            try:
                self._save()
            except OSError:
                # Delivery might have happened. Never retry an unknown outcome.
                job.update(status="interrupted", active=False)
                logging.exception("Cannot persist outcome for %s, paused", sid)

    def _next_run(self, recurrence: str) -> float:
        """Calculate next run timestamp from recurrence string."""
        now = datetime.now()
        if recurrence == "daily":
            return (now + timedelta(days=1)).timestamp()
        if recurrence == "weekly":
            return (now + timedelta(weeks=1)).timestamp()
        if recurrence == "hourly":
            return (now + timedelta(hours=1)).timestamp()
        if recurrence.startswith("minutely:"):
            mins = int(recurrence.split(":")[1])
            return (now + timedelta(minutes=mins)).timestamp()
        if recurrence.startswith("hourly:"):
            hrs = int(recurrence.split(":")[1])
            return (now + timedelta(hours=hrs)).timestamp()
        return (now + timedelta(days=1)).timestamp()

    def add(
        self,
        task: str,
        time_str: str,
        recurrence: Optional[str] = None,
        callback: Optional[Callable] = None,
    ) -> str:
        """Add a scheduled task. Returns schedule ID."""
        import uuid
        dt = parse_time(time_str)
        if not dt:
            # Try to auto-detect recurrence
            recurrence = detect_recurrence(time_str) or recurrence
            if not recurrence:
                return f"⚠️ Could not parse time: '{time_str}'"
            dt = datetime.now() + timedelta(minutes=1)

        # Auto-detect recurrence from text if not explicit
        if not recurrence:
            recurrence = detect_recurrence(time_str)

        sid = f"sched_{uuid.uuid4().hex[:8]}"
        sched = {
            "id": sid,
            "task": task,
            "time_str": time_str,
            "next_run": dt.timestamp(),
            "recurrence": recurrence,
            "active": True,
            "run_count": 0,
            "requires_callback": callback is not None,
            "created": time.time(),
            "last_run": None,
        }
        with self._lock:
            self._schedules[sid] = sched
            if callback:
                self._callbacks[sid] = callback
            self._save()

        dt_str = dt.strftime("%d %b %Y %H:%M")
        recur_str = f" (then {recurrence})" if recurrence else ""
        return f"✅ Scheduled: '{task}'\n  Next: {dt_str}{recur_str}\n  ID: {sid}"

    def cancel(self, sid: str) -> str:
        """Cancel a schedule by ID."""
        with self._lock:
            if sid in self._schedules:
                self._schedules[sid]["active"] = False
                self._save()
                return f"✅ Cancelled schedule: {sid}"
        return f"Schedule '{sid}' not found"

    def list_schedules(self) -> str:
        """List all active schedules."""
        with self._lock:
            visible = [dict(s) for s in self._schedules.values()
                       if s.get("active") or s.get("status") in
                       {"failed", "interrupted", "missing_callback"}]
        if not visible:
            return "📅 No active schedules"
        lines = ["📅 Scheduled tasks and failures"]
        for job in visible:
            when = datetime.fromtimestamp(job["next_run"]).strftime("%d %b %H:%M")
            status = job.get("status", "pending")
            next_run = f" → {when}" if job.get("active") else " (paused)"
            lines.append(f"  [{job['id']}] {job['task'][:40]} · {status}{next_run}")
        return "\n".join(lines)

    def start(self):
        """Start the scheduler background thread."""
        with self._lock:
            self._running = True
            if self._thread and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._worker, daemon=True, name="Scheduler")
            self._thread.start()

    def _worker(self):
        try:
            self._run_loop()
        finally:
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None
                    self._running = False

    def stop(self):
        with self._lock:
            self._running = False
            self._thread = None


# Global scheduler instance
_scheduler: Optional[SmartScheduler] = None

_scheduler_lock = threading.Lock()

def get_scheduler() -> SmartScheduler:
    global _scheduler
    with _scheduler_lock:
        if _scheduler is None:
            _scheduler = SmartScheduler()
            _scheduler.start()
    return _scheduler


# ══════════════════════════════════════════════════════════════════════
#  TOOL FUNCTIONS
# ══════════════════════════════════════════════════════════════════════

def t_schedule(task: str, when: str, repeat: str = "") -> str:
    """
    Task schedule karo.
    task: What to do ("screenshot lo", "system check karo")
    when: When ("kal subah 9 baje", "15 minute mein", "har Monday 10 AM")
    repeat: Override recurrence ("daily", "weekly", "hourly", "")
    """
    sched = get_scheduler()
    recurrence = repeat if repeat else None
    return sched.add(task, when, recurrence=recurrence)


def t_schedule_list() -> str:
    """All scheduled tasks dikhao."""
    return get_scheduler().list_schedules()


def t_schedule_cancel(schedule_id: str) -> str:
    """Schedule cancel karo by ID."""
    return get_scheduler().cancel(schedule_id)


def t_reminder(message: str, when: str) -> str:
    """Quick reminder set karo."""
    task = f"Reminder: {message}"
    return t_schedule(task, when)


def t_parse_time_debug(text: str) -> str:
    """Debug: parse time string and show result."""
    dt = parse_time(text)
    recur = detect_recurrence(text)
    if dt:
        diff = dt - datetime.now()
        return f"✅ Parsed time: {dt.strftime('%d %b %Y %H:%M')} (in {diff})\nRecurrence: {recur or 'none'}"
    return f"❌ Could not parse: '{text}'\nRecurrence: {recur or 'none'}"
