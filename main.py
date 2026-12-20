import hashlib
import html
import os
import re
import smtplib
import sqlite3
from datetime import datetime, timezone
from email.message import EmailMessage

import requests

from config import PROFILE
from sources import fetch_adzuna, fetch_jooble, fetch_greenhouse, fetch_lever

DB_PATH = "jobs.db"
DASHBOARD_PATH = "docs/index.html"

SENIOR_PATTERN = re.compile(
    r"\b(senior|sr|principal|lead|manager|architect|director|head|chief|vice president)\b",
    re.IGNORECASE,
)
EXPERIENCE_PATTERN = re.compile(
    r"(\d{1,2})\s*(?:\+|-|–|to)?\s*(?:\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
BATCH_PATTERN = re.compile(
    r"(20\d\d)\s*(?:batch|passing|passout|pass-out|graduates?)",
    re.IGNORECASE,
)

DASHBOARD_TEMPLATE = """<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MechHire – Rahul</title>
<style>
body{margin:0;font-family:system-ui,Arial,sans-serif;background:#0b1220;color:#e5e7eb}
header{padding:24px;background:#111a2e;border-bottom:1px solid #1e293b}
h1{margin:0;font-size:22px}
main{padding:20px;max-width:900px;margin:auto}
input{width:100%;padding:12px;border-radius:10px;border:1px solid #334155;background:#0f172a;color:#e5e7eb;font-size:16px;box-sizing:border-box}
.card{background:#111a2e;border:1px solid #1e293b;border-radius:14px;padding:16px;margin:14px 0;position:relative}
.score{position:absolute;right:16px;top:16px;background:#0ea5e9;color:#02131f;font-weight:700;border-radius:999px;padding:4px 12px}
h3{margin:0 0 6px 0;font-size:18px;padding-right:70px}
.tags{color:#7dd3fc;font-size:14px}
.meta{color:#94a3b8;font-size:13px}
a{color:#38bdf8}
</style></head>
<body>
<header>
  <h1>⚙️ MechHire — Rahul's Job Board</h1>
  <p style="margin:6px 0 0;color:#94a3b8">Updated: __UPDATED__ · __COUNT__ jobs</p>
</header>
<main>
  <input id="q" placeholder="Filter by title, company, location or skill…">
  __CARDS__
</main>
<script>
document.getElementById('q').addEventListener('input', e => {
  const v = e.target.value.toLowerCase();
  document.querySelectorAll('.card').forEach(c => {
    c.style.display = c.innerText.toLowerCase().includes(v) ? '' : 'none';
  });
});
</script>
</body></html>"""


def esc(value):
    return html.escape(str(value or ""), quote=True)


def to_plain(text):
    """Convert the HTML message to plain text, keeping links as 'label: url'."""
    text = re.sub(r'<a href="([^"]+)">([^<]+)</a>', r"\2: \1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text)


def job_key(job):
    raw = f"{job['company']}|{job['title']}|{job['location']}".lower()
    raw = re.sub(r"[^a-z0-9]+", " ", raw).strip()
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def check_eligibility(job):
    text = f"{job['title']} {job['description']}"
    if SENIOR_PATTERN.search(job["title"]):
        return False, "senior or managerial title"

    years = [int(y) for y in EXPERIENCE_PATTERN.findall(text)]
    if years and min(years) > PROFILE["max_years_experience"]:
        return False, f"requires {min(years)}+ years"

    batches = [int(b) for b in BATCH_PATTERN.findall(text)]
    if batches and not any(b in PROFILE["batch_years"] for b in batches):
        return False, "graduation batch mismatch"

    return True, "ok"


def score_job(job):
    text = f"{job['title']} {job['description']}".lower()
    score, matched = 0, []

    for keyword, weight in PROFILE["keywords"].items():
        if re.search(rf"\b{re.escape(keyword)}\b", text):
            score += weight
            matched.append(keyword)

    title = job["title"].lower()
    if any(word in title for word in PROFILE["title_boost"]):
        score += 10

    location = job["location"].lower()
    if any(place in location for place in PROFILE["preferred_locations"]):
        score += 5

    return score, matched


def send_telegram(text):
    token = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat_id:
        print("[Telegram] skipped: token or chat id missing")
        return

    text = text[:4000]  # Telegram limit is 4096 characters
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        r = requests.post(url, json=payload, timeout=20)
        if r.status_code == 400:
            # Retry as plain text in case the HTML formatting caused the error
            r = requests.post(
                url,
                json={
                    "chat_id": chat_id,
                    "text": to_plain(text),
                    "disable_web_page_preview": True,
                },
                timeout=20,
            )
        if r.status_code == 200:
            print("[Telegram] sent")
        else:
            print(f"[Telegram] failed {r.status_code}: {r.text}")
    except Exception as e:
        print(f"[Telegram] error: {e}")


def send_email(subject, body):
    sender = (os.getenv("EMAIL_FROM") or "").strip()
    password = (os.getenv("EMAIL_APP_PASSWORD") or "").replace(" ", "").strip()
    recipient = (os.getenv("EMAIL_TO") or "").strip() or sender
    if not sender or not password:
        print("[Email] skipped: sender or password missing")
        return

    try:
        msg = EmailMessage()
        msg["Subject"] = subject.replace("\r", " ").replace("\n", " ")
        msg["From"] = sender
        msg["To"] = recipient
        msg.set_content(body)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender, password)
            server.send_message(msg)
        print("[Email] sent")
    except Exception as e:
        print(f"[Email] failed: {e}")


def format_telegram(job):
    return (
        f"<b>🚨 NEW JOB • Score {job['score']}</b>\n"
        f"<b>{esc(job['title'])}</b>\n"
        f"🏢 {esc(job['company'])}\n"
        f"📍 {esc(job['location'])}\n"
        f"🔎 Matched: {esc(', '.join(job['matched'][:6]))}\n"
        f"🔗 <a href=\"{esc(job['url'])}\">View & apply</a>\n"
        f"Source: {esc(job['source'])}"
    )


def format_email(jobs):
    blocks = []
    for j in jobs:
        blocks.append(
            f"{j['title']} — {j['company']} ({j['location']})\n"
            f"Score: {j['score']} | Matched: {', '.join(j['matched'])}\n"
            f"Source: {j['source']}\n"
            f"{j['url']}\n"
        )
    return "\n".join(blocks)


def render_dashboard(con, updated):
    rows = con.execute(
        """SELECT title, company, location, url, source, score, matched, first_seen
           FROM jobs ORDER BY score DESC, first_seen DESC LIMIT 500"""
    ).fetchall()

    cards = []
    for title, company, location, url, source, score, matched, first_seen in rows:
        cards.append(
            f'<div class="card"><span class="score">{score}</span>'
            f"<h3>{esc(title)}</h3>"
            f"<p><b>{esc(company)}</b> · {esc(location)}</p>"
            f'<p class="tags">{esc(matched)}</p>'
            f'<p class="meta">Source: {esc(source)} · First seen: {esc(first_seen)}</p>'
            f'<a href="{esc(url)}" target="_blank" rel="noopener">Open job →</a></div>'
        )

    page = (
        DASHBOARD_TEMPLATE
        .replace("__UPDATED__", updated)
        .replace("__COUNT__", str(len(rows)))
        .replace("__CARDS__", "\n".join(cards) or "<p>No matching jobs yet.</p>")
    )
    os.makedirs(os.path.dirname(DASHBOARD_PATH), exist_ok=True)
    with open(DASHBOARD_PATH, "w", encoding="utf-8") as f:
        f.write(page)


def main():
    con = sqlite3.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            key TEXT PRIMARY KEY, title TEXT, company TEXT, location TEXT,
            url TEXT, source TEXT, posted TEXT, score INTEGER,
            matched TEXT, first_seen TEXT
        )
    """)

    queries = PROFILE["search_queries"]
    raw = []
    raw += fetch_adzuna(queries)
    raw += fetch_jooble(queries)
    raw += fetch_greenhouse(PROFILE["greenhouse_boards"])
    raw += fetch_lever(PROFILE["lever_companies"])
    print(f"Fetched {len(raw)} raw postings")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    new_jobs = []

    for job in raw:
        if not job.get("title") or not job.get("url"):
            continue

        eligible, _reason = check_eligibility(job)
        if not eligible:
            continue

        score, matched = score_job(job)
        if score < PROFILE["min_score"]:
            continue

        key = job_key(job)
        exists = con.execute(
            "SELECT 1 FROM jobs WHERE key = ? OR url = ?", (key, job["url"])
        ).fetchone()
        if exists:
            continue

        con.execute(
            """INSERT INTO jobs (key, title, company, location, url, source,
                                 posted, score, matched, first_seen)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (key, job["title"], job["company"], job["location"], job["url"],
             job["source"], job["posted"], score, ", ".join(matched), now),
        )
        new_jobs.append({**job, "score": score, "matched": matched})

    con.commit()
    render_dashboard(con, now)
    con.close()

    new_jobs.sort(key=lambda j: j["score"], reverse=True)
    print(f"{len(new_jobs)} new matching jobs")

    # Status message only for manual runs, so scheduled runs stay quiet
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
        send_telegram(
            f"✅ MechHire manual run complete\n"
            f"Raw postings fetched: {len(raw)}\n"
            f"New matching jobs: {len(new_jobs)}"
        )

    if not new_jobs:
        return

    for job in new_jobs[:10]:  # limit Telegram messages per run
        send_telegram(format_telegram(job))

    send_email(
        f"[MechHire] {len(new_jobs)} new mechanical job(s)",
        format_email(new_jobs),
    )


if __name__ == "__main__":
    main()
