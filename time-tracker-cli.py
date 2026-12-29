# our dependencies
import argparse
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta 

# defining of CLI arguments
parser = argparse.ArgumentParser()
subparsers = parser.add_subparsers(dest="command", required=True)

create = subparsers.add_parser('create', help="create help")

start = subparsers.add_parser('start', help="create timer help")
start.add_argument('duration', type=int, help="duration of session in minutes")
start.add_argument('category', type=str, help='category of session')
start.add_argument('-s', '--subcategory', type=str, help='subcategory of session')
start.add_argument('-d', '--description', type=str, help='description of session')

stop = subparsers.add_parser('stop', help="stop timer help")

short_break = subparsers.add_parser('break', help="starts break session")
short_break.add_argument('-b', '--begin', action="store_true", help="begins a break session during ongoing session")
short_break.add_argument('-o', '--over', action="store_true", help="resumes the ongoing session")   

# acquiring arguments from command
args = parser.parse_args()

# intiating cursor for sqlite3 connection
con = sqlite3.connect("test2.db")
cur = con.cursor()
    
# logics-create
if args.command == 'create':
    # initiating the primary user_id
    user_id = uuid.uuid4()
    cur.executescript("""
        -- Stores local identity & snapshot metadata (one row per key)
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        -- Core ledger entries
        CREATE TABLE IF NOT EXISTS entries (
            id TEXT PRIMARY KEY,                      -- UUID v4 string
            user_id TEXT NOT NULL,                    -- UUID generated on `ledger init`
            category TEXT NOT NULL,                   -- e.g., 'study', 'work', 'gym'
            sub_category TEXT NOT NULL,               -- e.g., 'cs50x', 'dsa', 'pushups'
            description TEXT,                         -- optional short note / intent

            started_at TEXT NOT NULL,                 -- actual start date+time (UTC ISO-8601)
            ended_at TEXT DEFAULT NULL,               -- actual end date+time (NULL while running)

            planned_seconds INTEGER,                  -- target for timers
            break_seconds INTEGER NOT NULL DEFAULT 0, -- cached total break time (seconds)
            value INTEGER,                            -- net focus seconds (or reps for counter)

            synced_at TEXT                            -- NULL until included in a cloud snapshot
        );

        -- Exact break intervals (lets pause/resume stay stateless in Python)
        CREATE TABLE IF NOT EXISTS breaks (
            id TEXT PRIMARY KEY,
            entry_id TEXT NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,                            -- NULL while currently on break
            FOREIGN KEY (entry_id) REFERENCES entries(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_entries_started_at ON entries(started_at);
        CREATE INDEX IF NOT EXISTS idx_entries_cat_sub ON entries(category, sub_category);
        CREATE INDEX IF NOT EXISTS idx_entries_active ON entries(ended_at) WHERE ended_at IS NULL;
        CREATE INDEX IF NOT EXISTS idx_breaks_active ON breaks(ended_at) WHERE ended_at IS NULL;
    """)
    cur.execute("INSERT OR IGNORE INTO meta VALUES ('user_id', ?)", (str(user_id),))
    con.commit()
    print("table created")

# logic-timer-start
if args.command == 'start':
    user_id = cur.execute("SELECT value FROM meta WHERE key = 'user_id'").fetchone()[0]
    session_id = str(uuid.uuid1())
    start_time_str = datetime.now(timezone.utc).isoformat()
    time = args.duration * 60
    desc = args.description
    cur.execute("""
        INSERT INTO entries(id, user_id, category, sub_category, description, 
        started_at, planned_seconds)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (session_id, user_id, args.category, args.subcategory or 'general', 
            desc, start_time_str, time))
    con.commit()

# logic-timer-stop
if args.command == 'stop':
    rows = cur.execute("SELECT id, started_at FROM entries WHERE ended_at IS NULL").fetchone()
    entry_id, start_time = rows
    start_time = datetime.fromisoformat(start_time)
    end_time = datetime.now(timezone.utc)

    break_row = cur.execute("""
        SELECT b.started_at, b.ended_at FROM breaks AS b JOIN entries AS e 
        ON b.entry_id = e.id WHERE e.ended_at IS NULL AND b.ended_at IS NOT NULL
        """).fetchall()
    break_duration = timedelta(0)
    for b_start, b_end in break_row:
        break_duration += datetime.fromisoformat(b_end) - datetime.fromisoformat(b_start)
    delta = (end_time - start_time) - break_duration
    delta_seconds = int(delta.total_seconds())
    end_time = datetime.isoformat(end_time)
    # breaks = con.execute("SELECT breaks FROM breaks WHERE end_time IS NULL")

    cur.execute("UPDATE entries SET value = ? WHERE ended_at IS NULL", (delta_seconds,))
    cur.execute("UPDATE entries SET ended_at = ? WHERE ended_at IS NULL", (end_time,))
    con.commit()
    print("session closed")

# logic-break
# logic-break-start
if args.command == 'break' and args.begin:
    break_id = str(uuid.uuid1())
    start_time = datetime.now(timezone.utc).isoformat()
    entry_id = cur.execute("SELECT id FROM entries WHERE ended_at IS NULL").fetchone()[0]
    con.execute("INSERT INTO breaks VALUES (?, ?, ?, NULL)",(break_id, entry_id, start_time))
    con.commit()

#logic-break-stop
if args.command == 'break' and args.over:
    end_time = datetime.now(timezone.utc)
    start_time = cur.execute("SELECT started_at FROM breaks WHERE ended_at IS NULL").fetchone()[0]
    start_time = datetime.fromisoformat(start_time)
    break_delta = end_time - start_time
    cur.execute("UPDATE breaks SET ended_at = ? WHERE ended_at IS NULL", (end_time.isoformat(),))
    con.commit()
con.close()


