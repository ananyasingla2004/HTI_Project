"""Local HTI pilot server. Python 3.10+ standard library only."""

import argparse
import csv
import hashlib
import io
import json
import secrets
import sqlite3
import time
import zipfile
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from scenarios import ACTIONS, BY_ID, PRACTICE, SETS, advice, outcome

ROOT = Path(__file__).resolve().parent
VERSION = "short-pilot-v1"
MODES = {"pilot", "dry_run"}
ORDERS = ("ABC", "BCA", "CAB", "ACB", "CBA", "BAC")
TLX = ("mental", "physical", "temporal", "performance_demand", "effort", "frustration")
SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
 id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL, mode TEXT NOT NULL, version TEXT NOT NULL,
 experience TEXT NOT NULL, allocation INTEGER NOT NULL, condition_order TEXT NOT NULL,
 set_mapping TEXT NOT NULL, plan TEXT NOT NULL, phase_seconds INTEGER NOT NULL,
 started_utc TEXT NOT NULL, ended_utc TEXT, status TEXT NOT NULL, stage TEXT NOT NULL,
 block INTEGER NOT NULL DEFAULT 0, trial INTEGER NOT NULL DEFAULT 0,
 revision INTEGER NOT NULL DEFAULT 0, phase_at_ms INTEGER, notes TEXT
);
CREATE TABLE IF NOT EXISTS trials (
 session_id TEXT REFERENCES sessions(id), block INTEGER, trial INTEGER, condition TEXT NOT NULL,
 scenario_id TEXT NOT NULL, correct_action TEXT NOT NULL,
 assigned_advice TEXT, assigned_advice_correct INTEGER, advisor_error_type TEXT,
 displayed_advice TEXT, advice_reveal_prepared_utc TEXT,
 initial_choice TEXT, initial_response_ms INTEGER, initial_timeout INTEGER,
 initial_timing_valid INTEGER, initial_recorded_utc TEXT,
 final_choice TEXT, final_response_ms INTEGER, final_timeout INTEGER,
 final_timing_valid INTEGER, final_recorded_utc TEXT,
 PRIMARY KEY(session_id, block, trial)
);
CREATE TABLE IF NOT EXISTS workload (
 session_id TEXT REFERENCES sessions(id), block INTEGER, condition TEXT NOT NULL,
 mental INTEGER, physical INTEGER, temporal INTEGER, performance_demand INTEGER,
 effort INTEGER, frustration INTEGER, raw_tlx REAL, recorded_utc TEXT,
 PRIMARY KEY(session_id, block)
);
"""


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def now_ms():
    return time.time_ns() // 1_000_000


def allocation(index):
    order = ORDERS[index % 6]
    offset = (index % 6 + index // 6) % 3
    mapping = {c: "XYZ"[(i + offset) % 3] for i, c in enumerate("ABC")}
    return order, mapping, [[s["id"] for s in SETS[mapping[c]]] for c in order]


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class Store:
    def __init__(self, path, phase_seconds):
        self.path, self.phase_seconds = path, phase_seconds
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def db(self, write=False):
        db = sqlite3.connect(self.path, timeout=8)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def start(self, data):
        mode, exp = data.get("mode"), data.get("experience")
        if mode not in tuple(MODES) or exp not in ("none", "occasional", "monthly_plus", "not_reported"):
            raise Problem("Choose a session type and experience level.")
        if mode == "pilot" and data.get("consent_confirmed") is not True:
            raise Problem("Confirm that the participant has consented before starting a pilot session.")
        with self.db(True) as db:
            count = db.execute("SELECT COUNT(*) FROM sessions WHERE mode=? AND version=?", (mode, VERSION)).fetchone()[0]
            order, mapping, plan = allocation(count)
            token = secrets.token_urlsafe(24)
            sid = ("P-" if mode == "pilot" else "D-") + secrets.token_hex(5).upper()
            db.execute("""INSERT INTO sessions
                (id,token_hash,mode,version,experience,allocation,condition_order,set_mapping,plan,phase_seconds,
                 started_utc,status,stage) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (sid, token_hash(token), mode, VERSION, exp, count, order, json.dumps(mapping), json.dumps(plan),
                 self.phase_seconds, utc(), "active", "intro"))
            return {"token": token, "state": self.public(self.get(db, token))}

    @staticmethod
    def get(db, token):
        if not token or len(token) > 80:
            raise Problem("No active browsing session.", 404)
        s = db.execute("SELECT * FROM sessions WHERE token_hash=?", (token_hash(token),)).fetchone()
        if s is None:
            raise Problem("This session could not be found on this laptop.", 404)
        return s

    @staticmethod
    def task(s):
        return BY_ID[json.loads(s["plan"])[s["block"]][s["trial"]]]

    def public(self, s):
        b, t, stage = s["block"], s["trial"], s["stage"]
        r = {k: s[k] for k in ("id", "mode", "stage", "status", "revision", "phase_seconds")}
        r.update(block=b + 1, trial=t + 1, blocks=3, trials_per_block=4)
        if stage in ("intro", "practice"):
            r["practice"] = {k: v for k, v in PRACTICE.items() if k != "error"}
            r["practice_answer"] = outcome(PRACTICE)[0]
        if stage in ("initial", "final"):
            task = self.task(s)
            r["scenario"] = {k: v for k, v in task.items() if k != "error"}
            r["elapsed_ms"] = max(0, now_ms() - s["phase_at_ms"])
            c = s["condition_order"][b]
            if stage == "final" and c != "A":
                action, msg = advice(task)
                r["advice"] = action
                if c == "C":
                    r["explanation"] = msg
        return r

    def state(self, token):
        with self.db() as db:
            return self.public(self.get(db, token))

    def step(self, token, d):
        with self.db(True) as db:
            s = self.get(db, token)
            if s["status"] != "active" or type(d.get("revision")) is not int or d["revision"] != s["revision"]:
                raise Problem("This step has already changed. Reloading the saved session.", 409)
            stage, act, sid = s["stage"], d.get("action"), s["id"]
            b, t = s["block"], s["trial"]
            c = s["condition_order"][b]
            at, status, end, notes = None, "active", None, None
            if act == "abort":
                stage, status, end = "done", "aborted", utc()
            elif stage == "intro" and act == "continue":
                stage = "practice"
            elif stage == "practice" and act == "continue":
                stage = "ready"
            elif stage == "ready" and act == "begin":
                stage, at = "initial", now_ms()
                self.new_trial(db, s, b, t)
            elif stage in ("initial", "final") and act == "decision":
                self.record_decision(db, s, d)
                if stage == "initial":
                    stage, at = "final", now_ms()
                    if c != "A":
                        db.execute("""UPDATE trials SET displayed_advice=assigned_advice, advice_reveal_prepared_utc=?
                                      WHERE session_id=? AND block=? AND trial=?""", (utc(), sid, b + 1, t + 1))
                elif t < 3:
                    stage = "between"
                else:
                    stage = "workload"
            elif stage == "between" and act == "begin":
                t += 1
                stage, at = "initial", now_ms()
                self.new_trial(db, s, b, t)
            elif stage == "workload" and act == "ratings":
                scores = d.get("scores")
                if not isinstance(scores, dict) or any(type(scores.get(x)) is not int or not 0 <= scores[x] <= 100 for x in TLX):
                    raise Problem("Enter all six workload ratings, each from 0 to 100.")
                vals = [scores[k] for k in TLX]
                db.execute("INSERT INTO workload VALUES (?,?,?,?,?,?,?,?,?,?,?)", (sid, b + 1, c, *vals, sum(vals) / 6, utc()))
                if b < 2:
                    b, t, stage = b + 1, 0, "ready"
                else:
                    stage = "debrief"
            elif stage == "debrief" and act == "finish":
                notes = d.get("notes", "")
                if not isinstance(notes, str) or len(notes) > 1200:
                    raise Problem("Keep the optional notes under 1,200 characters.")
                stage, status, end = "done", "complete", utc()
                notes = notes.strip() or None
            else:
                raise Problem("This action is not available in the current step.")
            db.execute("""UPDATE sessions SET stage=?, status=?, ended_utc=?, notes=?, phase_at_ms=?, block=?,
                         trial=?, revision=revision+1 WHERE id=?""", (stage, status, end, notes, at, b, t, sid))
            return self.public(self.get(db, token))

    @staticmethod
    def new_trial(db, s, b, t):
        task = BY_ID[json.loads(s["plan"])[b][t]]
        c = s["condition_order"][b]
        gold = outcome(task)[0]
        recommendation = advice(task)[0] if c != "A" else None
        db.execute("""INSERT INTO trials (session_id,block,trial,condition,scenario_id,correct_action,
                  assigned_advice,assigned_advice_correct,advisor_error_type) VALUES (?,?,?,?,?,?,?,?,?)""",
                   (s["id"], b + 1, t + 1, c, task["id"], gold, recommendation,
                    int(recommendation == gold) if recommendation else None, task["error"] if recommendation else None))

    @staticmethod
    def record_decision(db, s, d):
        choice, ms, valid = d.get("choice"), d.get("ms"), d.get("valid")
        limit = s["phase_seconds"] * 1000
        if (choice not in (*ACTIONS, None) or type(ms) is not int or not 0 <= ms <= limit
                or type(valid) is not bool):
            raise Problem("Invalid decision or timer value.")
        if choice is None and now_ms() - s["phase_at_ms"] < limit - 350:
            raise Problem("The decision window has not expired.")
        if choice is not None and now_ms() - s["phase_at_ms"] > limit + 2000:
            choice = None  # server guard, with a small local delivery allowance
        timed_out = choice is None
        p = s["stage"]  # allowlisted by the state transition above
        db.execute(f"""UPDATE trials SET {p}_choice=?, {p}_response_ms=?, {p}_timeout=?,
                    {p}_timing_valid=?, {p}_recorded_utc=? WHERE session_id=? AND block=? AND trial=?""",
                   (choice, ms if not timed_out else None, int(timed_out), int(valid and not timed_out),
                    utc(), s["id"], s["block"] + 1, s["trial"] + 1))

    def export(self, mode):
        if mode not in MODES:
            raise Problem("Choose pilot or dry-run export.")
        rows = io.BytesIO()
        with self.db() as db, zipfile.ZipFile(rows, "w", zipfile.ZIP_DEFLATED) as z:
            db.execute("BEGIN")  # one consistent snapshot across all three tables
            datasets = {
                "sessions": """SELECT id,mode,version,experience,allocation,condition_order,set_mapping,phase_seconds,
                    started_utc,ended_utc,status,stage,notes FROM sessions WHERE mode=? ORDER BY started_utc,id""",
                "trials": """SELECT t.* FROM trials t JOIN sessions s ON s.id=t.session_id
                    WHERE s.mode=? ORDER BY s.started_utc,s.id,t.block,t.trial""",
                "workload": """SELECT w.* FROM workload w JOIN sessions s ON s.id=w.session_id
                    WHERE s.mode=? ORDER BY s.started_utc,s.id,w.block""",
            }
            for name, sql in datasets.items():
                f = io.StringIO(newline="")
                cursor = db.execute(sql, (mode,))
                w = csv.writer(f)
                w.writerow([x[0] for x in cursor.description])
                for row in cursor:
                    w.writerow([safe_cell(v) for v in row])
                z.writestr(name + ".csv", f.getvalue().encode("utf-8-sig"))
        return rows.getvalue()


def safe_cell(v):
    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + v
    return v


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_bytes(self, status, body, mime, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, obj):
        self.send_bytes(status, json.dumps(obj).encode(), "application/json; charset=utf-8")

    def route(self, method):
        try:
            target = urlsplit(self.path).path
            host = self.headers.get("Host", "")
            port = self.server.server_port
            if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                raise Problem("Open the supplied local browser address.", 403)
            origin = self.headers.get("Origin")
            if origin is not None and origin != f"http://{host}":
                raise Problem("Only local requests from this app are allowed.", 403)
            store = self.server.store
            token = self.headers.get("X-HTI-Session", "")
            assets = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                      "/style.css": ("style.css", "text/css")}
            if method == "GET" and target in assets:
                path, mime = assets[target]
                return self.send_bytes(200, (ROOT / "static" / path).read_bytes(), mime + "; charset=utf-8")
            if method == "GET" and target == "/api/state":
                return self.send_json(200, store.state(token))
            if method == "GET" and target in ("/exports/pilot", "/exports/dry_run"):
                mode = target.rsplit("/", 1)[1]
                return self.send_bytes(200, store.export(mode), "application/zip", f"hti_{mode}_data.zip")
            if method == "POST" and target in ("/api/start", "/api/step"):
                if self.headers.get_content_type() != "application/json":
                    raise Problem("The app expects JSON.", 415)
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 8192:
                    raise Problem("Invalid request size.")
                d = json.loads(self.rfile.read(size))
                if not isinstance(d, dict):
                    raise Problem("Invalid request body.")
                return self.send_json(200, store.start(d) if target == "/api/start" else store.step(token, d))
            raise Problem("Not found.", 404)
        except Problem as e:
            self.send_json(e.status, {"error": str(e)})
        except ValueError:
            self.send_json(400, {"error": "Invalid request body."})
        except (BrokenPipeError, ConnectionResetError):
            pass  # a completed transaction remains recoverable after reload
        except sqlite3.Error:
            self.send_json(503, {"error": "The local database is unavailable. Keep this page open and retry."})

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--seconds", type=int, choices=range(15, 121), metavar="15-120", default=30,
                   help="seconds per decision phase for new sessions (default: 30)")
    p.add_argument("--db", type=Path, default=ROOT / "data" / "trading_pilot.sqlite3")
    a = p.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", a.port), Handler) as server:
        server.store = Store(a.db.resolve(), a.seconds)
        print(f"Open http://127.0.0.1:{server.server_port} in your browser. Ctrl+C stops the app.", flush=True)
        print(f"Local database: {server.store.path}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
