# Local task recovery

From the checkout root, run `python -m bridge_core.task_queue --drill`. It creates a temporary SQLite database, simulates an expired worker, resumes from a checkpoint and verifies a separate backup. Expect one done task, two attempts and zero expired leases. Run `python -m pytest tests/test_task_queue.py` for the regression suite.

## Worker contract

This opt-in module promotes the queue from MAST PR #5. It leaves existing JSON schedules and live services untouched. Use one connection per worker on the same machine. Never share SQLite WAL files over a network drive. Keep the database outside the checkout, in a private directory.

```python
from contextlib import closing
from bridge_core.task_queue import TaskQueue, Worker

def count(payload, previous, checkpoint):
    value = (previous or {}).get("count", 0)
    for step in range(value + 1, payload["limit"] + 1):
        checkpoint({"count": step})
    return {"count": payload["limit"]}

with closing(TaskQueue("local.db")) as queue:
    queue.enqueue("count-1", {"kind": "count", "limit": 5})
    print(Worker(queue, {"count": count}).step())
    print(queue.summary())
```

A stable ID deduplicates equal submissions. Changed payloads require a new ID. Each step handles at most one item. Use short, repeatable local handlers and call checkpoint before the lease expires. A checkpoint extends the lease and stores progress. Failure retries use bounded exponential delay. Exhausted retries block dependent tasks. Successful handlers must return a nonempty JSON evidence object.

Execution is at least once. A lease prevents stale database writes but cannot undo side effects. Do not attach payments, publishing or message delivery. Cancellation is cooperative. A handler must stop on a rejected checkpoint.

## Inspect and recover

Run `python -m bridge_core.task_queue --status /path/to/local.db` for aggregate counts without task text, tokens or evidence. Expired leases are reclaimed on the next claim.

Use `queue.backup(new_path)` with a new private local filename. Backups include task data. For recovery, stop workers, keep the original files, inspect a separate copy of the snapshot and reconcile running tasks before allowing claims. Never overwrite an active database.
