import argparse
import sqlite3
import uuid
from datetime import datetime, timezone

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
short_break.add_argument('-s', '--start', help="starts a break session during ongoing session")
short_break.add_argument('-r', '--resume', help="resume the ongoing session")   

args = parser.parse_args()


con = sqlite3.connect("test.db")
cur = con.cursor()
    
#logics-create
if args.command == 'create':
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
            entry_type TEXT NOT NULL                  -- 'timer' | 'counter' | 'duration'
                CHECK (entry_type IN ('timer', 'counter', 'duration')),

            started_at TEXT NOT NULL,                 -- actual start date+time (UTC ISO-8601)
            ended_at TEXT,                            -- actual end date+time (NULL while running)

            planned_seconds INTEGER,                  -- optional target for timers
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
    """);
    con.commit()
    print("table created")

#logic-timer-start
if args.command == 'start':
    time = args.duration * 60
    con.execute("""
        INSERT INTO entries(category, sub_category, description, planned_seconds)
        VALUES (?, ?, ?, ?)
    """, (args.category, args.subcategory, args.description, time,))

#logic-timer-stop
if args.command == 'stop':
    con.execute("UPDATE entries SET ended_at = %s WHERE ended_at IS NULL", end_time)
    print("session clossed")

#logic-break
#logic-break-start
if args.command == 'break' and args.command == '--start':
    breaks = con.execute("SELECT breaks FROM breaks WHERE end_time IS NULL")
    con.commit()
    breaks_left = breaks.fetchone()
    if breaks_left == 0:
        raise ValueError;
    else:
        con.execute("UPDATE breaks WHERE ended_at IS NULL")
        con.commit()
        print("updated")


