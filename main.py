import hashlib
import html
import json
import os
import re
import smtplib
import sqlite3
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import requests

from config import PROFILE
from icons import make_icons
from sources import fetch_adzuna, fetch_jooble, fetch_greenhouse, fetch_lever

DB_PATH = "jobs.db"
DOCS_DIR = "docs"
DASHBOARD_URL = "https://rahulkoyilada.github.io/MechHire/"
MAX_ALERTS_PER_RUN = 10
IST = timezone(timedelta(hours=5, minutes=30))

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

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0b1220">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="MechHire">
<meta name="mobile-web-app-capable" content="yes">
<link rel="manifest" href="manifest.json">
<link rel="icon" type="image/png" sizes="192x192" href="icon-192.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<title>MechHire</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Arial,sans-serif;background:#0b1220;color:#e5e7eb;padding-bottom:env(safe-area-inset-bottom)}
header{position:sticky;top:0;z-index:5;padding:16px 16px 12px;background:#111a2e;border-bottom:1px solid #1e293b;padding-top:calc(16px + env(safe-area-inset-top))}
.row{display:flex;align-items:center;justify-content:space-between;gap:10px}
h1{margin:0;font-size:20px}
#status{margin:4px 0 0;color:#94a3b8;font-size:13px}
button{background:#0ea5e9;color:#02131f;border:0;border-radius:10px;padding:10px 14px;font-weight:700;font-size:14px;cursor:pointer}
main{padding:14px;max-width:720px;margin:auto}
input{width:100%;padding:13px;border-radius:12px;border:1px solid #334155;background:#0f172a;color:#e5e7eb;font-size:16px}
#count{color:#94a3b8;font-size:13px;margin:10px 2px 0}
.card{background:#111a2e;border:1px solid #1e293b;border-radius:14px;padding:14px;margin:12px 0}
.top{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}
h3{margin:0;font-size:17px;line-height:1.3}
.score{background:#0ea5e9;color:#02131f;font-weight:700;border-radius:999px;padding:3px 10px;font-size:13px;white-space:nowrap}
.company{margin:8px 0 4px;font-size:14px;color:#cbd5e1}
.tags{margin:4px 0;color:#7dd3fc;font-size:13px}
.meta{margin:4px 0 10px;color:#64748b;font-size:12px}
.btn{display:inline-block;background:#1e293b;color:#38bdf8;text-decoration:none;padding:9px 14px;border-radius:10px;font-weight:600;font-size:14px}
.empty{color:#94a3b8;text-align:center;padding:30px 10px}
</style>
</head>
<body>
<header>
  <div class="row">
    <h1>⚙️ MechHire</h1>
    <button id="refresh">Refresh</button>
  </div>
  <p id="status">Loading…</p>
</header>
<main>
  <input id="q" placeholder="Search title, company, location, skill…" autocomplete="off">
  <div id="count"></div>
  <div id="list"></div>
</main>
<script>
const $ = id => document.getElementById(id);
let jobs = [];

function makeEl(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}

function render() {
  const q = $('q').value.trim().toLowerCase();
  const list = $('list');
  list.replaceChildren();
  const shown = jobs.filter(j => !q || j.search.includes(q));
  $('count').textContent = shown.length + ' of ' + jobs.length + ' jobs';
  if (!shown.length) {
    list.append(makeEl('p', 'empty', jobs.length
      ? 'No jobs match your search.'
      : 'No jobs yet. New matches will appear here after the next check.'));
    return;
  }
  for (const j of shown) {
    const card = makeEl('article', 'card');
    const top = makeEl('div', 'top');
    top.append(makeEl('h3', '', j.title), makeEl('span', 'score', String(j.score)));
    card.append(top);
    card.append(makeEl('p', 'company', j.company + ' · ' + j.location));
    card.append(makeEl('p', 'tags', j.matched.join(' • ')));
    card.append(makeEl('p', 'meta', j.source + ' · found ' + j.first_seen));
    const a = makeEl('a', 'btn', 'Open job →');
    a.href = /^https?:\/\//.test(j.url) ? j.url : '#';
    a.target = '_blank';
    a.rel = 'noopener';
    card.append(a);
    list.append(card);
  }
}

async function load() {
  $('status').textContent = 'Loading latest jobs…';
  try {
    const res = await fetch('jobs.json?t=' + Date.now(), { cache: 'no-store' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    jobs = data.jobs || [];
    $('status').textContent = 'Last updated ' + data.updated;
  } catch (e) {
    $('status').textContent = 'Could not load jobs (' + e.message + '). Check your connection and tap Refresh.';
  }
  render();
}

$('q').addEventListener('input', render);
$('refresh').addEventListener('click', load);
document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
load();
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js');
</script>
</body>
</html>
"""

MANIFEST_JSON = """{
  "id": "./",
  "name": "MechHire - Rahul's Job Board",
  "short_name": "MechHire",
  "start_url": "./",
  "scope": "./",
  "display": "standalone",
  "background_color": "#0b1220",
  "theme_color": "#0b1220",
  "icons": [
    {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
    {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
    {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}
  ]
}
"""

SERVICE_WORKER_JS = """const CACHE = 'mechhire-v2';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  if (new URL(e.request.url).origin !== self.location.origin) return;
  e.respondWith((async () => {
    try {
      const res = await fetch(e.request);
      if (res.ok) {
        const cache = await caches.open(CACHE);
        cache.put(e.request, res.clone());
      }
      return res;
    } catch (err) {
      const cached = await caches.match(e.request);
      return cached || Response.error();
    }
  })());
});
"""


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


def init_db(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            key TEXT PRIMARY KEY, title TEXT, company TEXT, location TEXT,
            url TEXT, source TEXT, posted TEXT, score INTEGER,
            matched TEXT, first_seen TEXT, notified INTEGER DEFAULT 0
        )
    """)
    columns = [row[1] for row in con.execute("PRAGMA table_info(jobs)")]
    if "notified" not in columns:
        con.execute("ALTER TABLE jobs ADD COLUMN notified INTEGER DEFAULT 0")
    con.commit()


def store_new_jobs(con, raw, now_ist):
    stored = 0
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
                                 posted, score, matched, first_seen, notified)
               VALUES (?,?,?,?,?,?,?,?,?,?,0)""",
            (key, job["title"], job["company"], job["location"], job["url"],
             job["source"], job["posted"], score, ", ".join(matched), now_ist),
        )
        stored += 1

    con.commit()
    return stored


def get_pending(con):
    """Jobs that have not yet been delivered on any channel."""
    rows = con.execute(
        """SELECT key, title, company, location, url, source, score, matched
           FROM jobs WHERE notified = 0
           ORDER BY score DESC, first_seen DESC LIMIT ?""",
        (MAX_ALERTS_PER_RUN,),
    ).fetchall()
    return [
        {
            "key": key, "title": title, "company": company, "location": location,
            "url": url, "source": source, "score": score,
            "matched": [m for m in (matched or "").split(", ") if m],
        }
        for key, title, company, location, url, source, score, matched in rows
    ]


def send_telegram(text):
    token = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat_id:
        print("[Telegram] skipped: token or chat id missing")
        return False

    text = text[:4000]  # Telegram limit is 4096 characters
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        r = requests.post(
            url,
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                  "disable_web_page_preview": True},
            timeout=20,
        )
        if r.status_code == 400:
            # Retry as plain text in case the HTML formatting was rejected
            r = requests.post(
                url,
                json={"chat_id": chat_id, "text": to_plain(text),
                      "disable_web_page_preview": True},
                timeout=20,
            )
        if r.status_code == 200:
            print("[Telegram] sent")
            return True
        print(f"[Telegram] failed {r.status_code}: {r.text}")
    except Exception as e:
        print(f"[Telegram] error: {e}")
    return False


def send_email(subject, body):
    sender = (os.getenv("EMAIL_FROM") or "").strip()
    password = (os.getenv("EMAIL_APP_PASSWORD") or "").replace(" ", "").strip()
    recipient = (os.getenv("EMAIL_TO") or "").strip() or sender
    if not sender or not password:
        print("[Email] skipped: sender or password missing")
        return False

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
        return True
    except Exception as e:
        print(f"[Email] failed: {e}")
        return False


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
    blocks.append(f"Open your dashboard: {DASHBOARD_URL}")
    return "\n".join(blocks)


def write_site(con, updated):
    rows = con.execute(
        """SELECT title, company, location, url, source, score, matched, first_seen
           FROM jobs ORDER BY score DESC, first_seen DESC LIMIT 300"""
    ).fetchall()

    jobs = []
    for title, company, location, url, source, score, matched, first_seen in rows:
        tags = [m for m in (matched or "").split(", ") if m]
        jobs.append({
            "title": title, "company": company, "location": location,
            "url": url, "source": source, "score": score,
            "matched": tags, "first_seen": first_seen,
            "search": " ".join(
                [title or "", company or "", location or "", source or "", " ".join(tags)]
            ).lower(),
        })

    os.makedirs(DOCS_DIR, exist_ok=True)
    text_files = {
        "jobs.json": json.dumps(
            {"updated": updated, "count": len(jobs), "jobs": jobs},
            ensure_ascii=False,
        ),
        "index.html": INDEX_HTML,
        "manifest.json": MANIFEST_JSON,
        "sw.js": SERVICE_WORKER_JS,
    }
    for name, content in text_files.items():
        with open(os.path.join(DOCS_DIR, name), "w", encoding="utf-8") as f:
            f.write(content)

    for name, data in make_icons().items():
        with open(os.path.join(DOCS_DIR, name), "wb") as f:
            f.write(data)


def main():
    con = sqlite3.connect(DB_PATH)
    init_db(con)

    queries = PROFILE["search_queries"]
    raw = []
    raw += fetch_adzuna(queries)
    raw += fetch_jooble(queries)
    raw += fetch_greenhouse(PROFILE["greenhouse_boards"])
    raw += fetch_lever(PROFILE["lever_companies"])
    print(f"Fetched {len(raw)} raw postings")

    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    stored = store_new_jobs(con, raw, now_ist)
    print(f"{stored} new matching jobs stored")

    pending = get_pending(con)
    print(f"{len(pending)} jobs waiting to be sent")

    if pending:
        delivered = set()
        for job in pending:
            if send_telegram(format_telegram(job)):
                delivered.add(job["key"])

        subject = f"[MechHire] {len(pending)} new mechanical job(s)"
        if send_email(subject, format_email(pending)):
            delivered = {job["key"] for job in pending}

        if delivered:
            con.executemany(
                "UPDATE jobs SET notified = 1 WHERE key = ?",
                [(key,) for key in delivered],
            )
            con.commit()
        print(f"{len(delivered)} jobs marked as sent")

    write_site(con, now_ist)
    con.close()

    # Status message only for manual runs, so scheduled runs stay quiet
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
        send_telegram(
            f"✅ MechHire manual run complete\n"
            f"Raw postings fetched: {len(raw)}\n"
            f"New matching jobs: {stored}\n"
            f"Sent now: {len(pending)}\n"
            f"Dashboard: {DASHBOARD_URL}"
        )


if __name__ == "__main__":
    main()
