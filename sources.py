import html
import os
import re

import requests

TIMEOUT = 20


def clean_text(text):
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_adzuna(queries, country="in"):
    app_id = os.getenv("ADZUNA_APP_ID")
    app_key = os.getenv("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        print("[Adzuna] skipped: keys missing")
        return []

    jobs = []
    for query in queries:
        try:
            r = requests.get(
                f"https://api.adzuna.com/v1/api/jobs/{country}/search/1",
                params={
                    "app_id": app_id,
                    "app_key": app_key,
                    "what": query,
                    "results_per_page": 50,
                    "max_days_old": 14,
                    "sort_by": "date",
                    "content-type": "application/json",
                },
                timeout=TIMEOUT,
            )
            print(f"[Adzuna] '{query}' status={r.status_code}")
            r.raise_for_status()
            results = r.json().get("results", [])
            print(f"[Adzuna] '{query}' -> {len(results)} results")
            for item in results:
                jobs.append({
                    "title": item.get("title", ""),
                    "company": (item.get("company") or {}).get("display_name", ""),
                    "location": (item.get("location") or {}).get("display_name", ""),
                    "url": item.get("redirect_url", ""),
                    "description": clean_text(item.get("description", "")),
                    "source": "Adzuna",
                    "posted": item.get("created", ""),
                })
        except Exception as e:
            print(f"[Adzuna] '{query}' failed: {e}")
    return jobs


def fetch_jooble(queries, location="India"):
    key = os.getenv("JOOBLE_API_KEY")
    if not key:
        print("[Jooble] skipped: key missing")
        return []

    jobs = []
    for query in queries:
        try:
            r = requests.post(
                f"https://jooble.org/api/{key}",
                json={"keywords": query, "location": location, "page": "1"},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            for item in r.json().get("jobs", []):
                jobs.append({
                    "title": item.get("title", ""),
                    "company": item.get("company", ""),
                    "location": item.get("location", ""),
                    "url": item.get("link", ""),
                    "description": clean_text(item.get("snippet", "")),
                    "source": "Jooble",
                    "posted": item.get("updated", ""),
                })
        except Exception as e:
            print(f"[Jooble] '{query}' failed: {e}")
    return jobs


def fetch_greenhouse(boards):
    jobs = []
    for board in boards:
        try:
            r = requests.get(
                f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs",
                params={"content": "true"},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            for item in r.json().get("jobs", []):
                jobs.append({
                    "title": item.get("title", ""),
                    "company": board,
                    "location": (item.get("location") or {}).get("name", ""),
                    "url": item.get("absolute_url", ""),
                    "description": clean_text(item.get("content", "")),
                    "source": f"Greenhouse:{board}",
                    "posted": item.get("updated_at", ""),
                })
        except Exception as e:
            print(f"[Greenhouse:{board}] failed: {e}")
    return jobs


def fetch_lever(companies):
    jobs = []
    for company in companies:
        try:
            r = requests.get(
                f"https://api.lever.co/v0/postings/{company}",
                params={"mode": "json"},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            for item in r.json():
                categories = item.get("categories") or {}
                jobs.append({
                    "title": item.get("text", ""),
                    "company": company,
                    "location": categories.get("location", ""),
                    "url": item.get("hostedUrl", ""),
                    "description": clean_text(item.get("descriptionPlain", "")),
                    "source": f"Lever:{company}",
                    "posted": str(item.get("createdAt", "")),
                })
        except Exception as e:
            print(f"[Lever:{company}] failed: {e}")
    return jobs
