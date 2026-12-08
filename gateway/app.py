import os
import json
import sqlite3
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from flask import Flask, jsonify, render_template, request


app = Flask(__name__)


# ============================================================
# Configuration
# ============================================================

WINDMILL_URL = os.environ.get(
    "WINDMILL_URL",
    "https://cnr-juniper.hpc.uidaho.edu"
).rstrip("/")
WORKSPACE = os.environ.get("WINDMILL_WORKSPACE", "bidhan")

WM_TOKEN = os.environ.get("WM_TOKEN")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "cnr_runs.db")

# ============================================================
# Database
# ============================================================

def get_db():
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    return db


def prettify_script_name(script_path):
    if not script_path:
        return "Unknown Workflow"

    name = script_path.split("/")[-1]

    return (
        name
        .replace("_", " ")
        .replace("-", " ")
        .title()
    )


def init_db():
    db = get_db()

    # Create table for a brand-new installation
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            job_id TEXT PRIMARY KEY,
            script_path TEXT NOT NULL,
            display_name TEXT,
            arguments TEXT,
            status TEXT NOT NULL,
            submitted_at TEXT NOT NULL,
            started_at TEXT,
            completed_at TEXT,
            duration_ms INTEGER,
            success INTEGER,
            result TEXT,
            logs TEXT,
            worker TEXT,
            language TEXT,
            error TEXT
        )
        """
    )

    # --------------------------------------------------------
    # Database migration for older versions
    # --------------------------------------------------------

    existing_columns = {
        row["name"]
        for row in db.execute(
            "PRAGMA table_info(runs)"
        ).fetchall()
    }

    required_columns = {
        "display_name": "TEXT",
        "started_at": "TEXT",
        "completed_at": "TEXT",
        "duration_ms": "INTEGER",
        "success": "INTEGER",
        "result": "TEXT",
        "logs": "TEXT",
        "worker": "TEXT",
        "language": "TEXT",
        "error": "TEXT",
    }

    for column_name, column_type in required_columns.items():
        if column_name not in existing_columns:
            db.execute(
                f"""
                ALTER TABLE runs
                ADD COLUMN {column_name} {column_type}
                """
            )

    # Fill display names for older rows
    old_rows = db.execute(
        """
        SELECT job_id, script_path
        FROM runs
        WHERE display_name IS NULL
           OR display_name = ''
        """
    ).fetchall()

    for row in old_rows:
        db.execute(
            """
            UPDATE runs
            SET display_name = ?
            WHERE job_id = ?
            """,
            (
                prettify_script_name(
                    row["script_path"]
                ),
                row["job_id"],
            ),
        )

    db.commit()
    db.close()


init_db()


# ============================================================
# Helpers
# ============================================================

def now_iso():
    return datetime.now(
        timezone.utc
    ).isoformat()


def windmill_headers():
    if not WM_TOKEN:
        raise RuntimeError(
            "WM_TOKEN is not configured. "
            "Run: export WM_TOKEN='YOUR_TOKEN'"
        )

    return {
        "Authorization": f"Bearer {WM_TOKEN}",
        "Content-Type": "application/json",
    }


def readable_windmill_error(response):
    try:
        payload = response.json()

        if isinstance(payload, dict):
            return (
                payload.get("error")
                or payload.get("message")
                or payload
            )

        return payload

    except Exception:
        return (
            response.text
            or f"HTTP {response.status_code}"
        )


def save_new_run(
    job_id,
    script_path,
    arguments,
):
    db = get_db()

    db.execute(
        """
        INSERT OR REPLACE INTO runs (
            job_id,
            script_path,
            display_name,
            arguments,
            status,
            submitted_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            job_id,
            script_path,
            prettify_script_name(
                script_path
            ),
            json.dumps(arguments),
            "submitted",
            now_iso(),
        ),
    )

    db.commit()
    db.close()


def extract_error(result):
    if not isinstance(result, dict):
        return None

    error_value = result.get("error")

    if error_value is None:
        return None

    if isinstance(error_value, dict):
        return (
            error_value.get("message")
            or json.dumps(error_value)
        )

    return str(error_value)


def update_local_run(job):
    job_id = job.get("id")

    if not job_id:
        return

    result = job.get("result")

    completed = (
        job.get("type")
        == "CompletedJob"
    )

    # Windmill execution status
    if completed:
        status = (
            "completed"
            if job.get("success")
            else "failed"
        )
    else:
        status = "running"

    # Application-level failure
    if (
        completed
        and isinstance(result, dict)
        and result.get("status") == "failed"
    ):
        status = "failed"

    error_text = None

    if status == "failed":
        error_text = extract_error(
            result
        )

    script_path = job.get(
        "script_path"
    )

    display_name = (
        prettify_script_name(
            script_path
        )
        if script_path
        else None
    )

    db = get_db()

    db.execute(
        """
        UPDATE runs
        SET
            script_path = COALESCE(?, script_path),
            display_name = COALESCE(?, display_name),
            status = ?,
            started_at = ?,
            completed_at = ?,
            duration_ms = ?,
            success = ?,
            result = ?,
            logs = ?,
            worker = ?,
            language = ?,
            error = ?
        WHERE job_id = ?
        """,
        (
            script_path,
            display_name,
            status,
            job.get("started_at"),
            job.get("completed_at"),
            job.get("duration_ms"),
            (
                1
                if job.get("success")
                else 0
                if completed
                else None
            ),
            (
                json.dumps(result)
                if result is not None
                else None
            ),
            job.get("logs"),
            job.get("worker"),
            job.get("language"),
            error_text,
            job_id,
        ),
    )

    db.commit()
    db.close()


def fetch_windmill_job(
    job_id
):
    url = (
        f"{WINDMILL_URL}"
        f"/api/w/{WORKSPACE}"
        f"/jobs_u/get/{job_id}"
    )

    response = requests.get(
        url,
        headers=windmill_headers(),
        timeout=30,
    )

    if not response.ok:
        raise RuntimeError(
            str(
                readable_windmill_error(
                    response
                )
            )
        )

    job = response.json()

    update_local_run(job)

    return job


def serialize_run(row):
    run = dict(row)

    for field in (
        "arguments",
        "result",
    ):
        if run.get(field):
            try:
                run[field] = json.loads(
                    run[field]
                )
            except Exception:
                pass

    if not run.get("display_name"):
        run["display_name"] = (
            prettify_script_name(
                run.get("script_path")
            )
        )

    return run


# ============================================================
# Web pages
# ============================================================

@app.route("/")
def dashboard():
    return render_template(
        "index.html"
    )


@app.route(
    "/runs/<job_id>"
)
def run_detail(job_id):
    return render_template(
        "run.html",
        job_id=job_id,
    )


# ============================================================
# Health
# ============================================================

@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "windmill": WINDMILL_URL,
        "workspace": WORKSPACE,
        "token_configured": bool(
            WM_TOKEN
        ),
    })


# ============================================================
# Job submission
# Used by terminal CLI
# ============================================================

@app.route(
    "/api/jobs",
    methods=["POST"]
)
def create_job():
    try:
        data = request.get_json(
            silent=True
        ) or {}

        script_path = str(
            data.get(
                "script_path",
                ""
            )
        ).strip()

        arguments = data.get(
            "arguments",
            {}
        )

        if not script_path:
            return jsonify({
                "error":
                    "script_path is required."
            }), 400

        if not isinstance(
            arguments,
            dict
        ):
            return jsonify({
                "error":
                    "arguments must be "
                    "a JSON object."
            }), 400

        encoded_path = quote(
            script_path,
            safe="/",
        )

        url = (
            f"{WINDMILL_URL}"
            f"/api/w/{WORKSPACE}"
            f"/jobs/run/p/"
            f"{encoded_path}"
        )

        response = requests.post(
            url,
            headers=windmill_headers(),
            json=arguments,
            timeout=30,
        )

        if not response.ok:
            return jsonify({
                "error":
                    readable_windmill_error(
                        response
                    )
            }), response.status_code

        job_id = (
            response.text
            .strip()
            .strip('"')
        )

        save_new_run(
            job_id,
            script_path,
            arguments,
        )

        return jsonify({
            "job_id": job_id,
            "script_path":
                script_path,
            "status":
                "submitted",
            "dashboard_url":
                f"/runs/{job_id}",
        }), 201

    except Exception as exc:
        return jsonify({
            "error": str(exc)
        }), 500


# ============================================================
# Job details
# ============================================================

@app.route(
    "/api/jobs/<job_id>"
)
def get_job(job_id):
    try:
        job = fetch_windmill_job(
            job_id
        )

        return jsonify(job)

    except Exception as exc:
        return jsonify({
            "error": str(exc)
        }), 500


@app.route(
    "/api/jobs/<job_id>/result"
)
def get_job_result(job_id):
    try:
        job = fetch_windmill_job(
            job_id
        )

        return jsonify({
            "job_id": job_id,
            "success":
                job.get("success"),
            "result":
                job.get("result"),
        })

    except Exception as exc:
        return jsonify({
            "error": str(exc)
        }), 500


@app.route(
    "/api/jobs/<job_id>/logs"
)
def get_job_logs(job_id):
    try:
        job = fetch_windmill_job(
            job_id
        )

        return jsonify({
            "job_id": job_id,
            "logs":
                job.get("logs")
                or "",
        })

    except Exception as exc:
        return jsonify({
            "error": str(exc)
        }), 500


# ============================================================
# Run history
# ============================================================

@app.route("/api/runs")
def list_runs():
    status_filter = (
        request.args.get(
            "status",
            ""
        )
        .strip()
    )

    search = (
        request.args.get(
            "search",
            ""
        )
        .strip()
    )

    db = get_db()

    query = """
        SELECT *
        FROM runs
        WHERE 1=1
    """

    params = []

    if status_filter:
        query += (
            " AND status = ?"
        )

        params.append(
            status_filter
        )

    if search:
        query += """
            AND (
                script_path LIKE ?
                OR display_name LIKE ?
                OR job_id LIKE ?
                OR arguments LIKE ?
            )
        """

        wildcard = (
            f"%{search}%"
        )

        params.extend([
            wildcard,
            wildcard,
            wildcard,
            wildcard,
        ])

    query += """
        ORDER BY submitted_at DESC
        LIMIT 250
    """

    rows = db.execute(
        query,
        params,
    ).fetchall()

    db.close()

    return jsonify([
        serialize_run(row)
        for row in rows
    ])


# ============================================================
# Summary
# ============================================================

@app.route("/api/summary")
def summary():
    db = get_db()

    total = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM runs
        """
    ).fetchone()["count"]

    active = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM runs
        WHERE status IN (
            'submitted',
            'running'
        )
        """
    ).fetchone()["count"]

    completed = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM runs
        WHERE status = 'completed'
        """
    ).fetchone()["count"]

    failed = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM runs
        WHERE status = 'failed'
        """
    ).fetchone()["count"]

    avg_runtime = db.execute(
        """
        SELECT AVG(duration_ms) AS value
        FROM runs
        WHERE
            duration_ms IS NOT NULL
            AND status = 'completed'
        """
    ).fetchone()["value"]

    db.close()

    return jsonify({
        "total": total,
        "active": active,
        "completed": completed,
        "failed": failed,
        "avg_runtime_ms":
            avg_runtime,
    })


# ============================================================
# Active jobs
# ============================================================

@app.route("/api/active")
def active_runs():
    db = get_db()

    rows = db.execute(
        """
        SELECT *
        FROM runs
        WHERE status IN (
            'submitted',
            'running'
        )
        ORDER BY submitted_at DESC
        """
    ).fetchall()

    db.close()

    return jsonify([
        serialize_run(row)
        for row in rows
    ])


# ============================================================
# Recent failures
# ============================================================

@app.route("/api/failures")
def failures():
    db = get_db()

    rows = db.execute(
        """
        SELECT *
        FROM runs
        WHERE status = 'failed'
        ORDER BY submitted_at DESC
        LIMIT 5
        """
    ).fetchall()

    db.close()

    return jsonify([
        serialize_run(row)
        for row in rows
    ])


# ============================================================
# Refresh active jobs
# ============================================================

@app.route(
    "/api/refresh",
    methods=["POST"]
)
def refresh_active_jobs():
    db = get_db()

    rows = db.execute(
        """
        SELECT job_id
        FROM runs
        WHERE status IN (
            'submitted',
            'running'
        )
        """
    ).fetchall()

    db.close()

    refreshed = []

    for row in rows:
        try:
            fetch_windmill_job(
                row["job_id"]
            )

            refreshed.append(
                row["job_id"]
            )

        except Exception:
            pass

    return jsonify({
        "refreshed":
            refreshed
    })


# ============================================================
# Start
# ============================================================

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=8000,
        debug=True,
    )
