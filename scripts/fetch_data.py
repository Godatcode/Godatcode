#!/usr/bin/env python3
"""
Collect everything the profile cards need and write it to data/:

  data/contributions.json  daily contribution counts for the last year, scraped from the
                           public calendar fragment GitHub serves for the profile page,
                           plus derived numbers (streaks, best day, monthly totals).
  data/profile.json        repo counts, live deployments and languages, from the REST API.

GITHUB_TOKEN is optional (it only raises the API rate limit). If the API call fails the
previous profile.json is kept, so a flaky run never blanks a card.
"""
import datetime
import json
import os
import re
import sys

import requests
from bs4 import BeautifulSoup

USER = os.environ.get("GH_PROFILE_USER", "Godatcode")
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "data")
UA = {"User-Agent": "godatcode-profile-cards"}


# ---- contributions ------------------------------------------------------------
def scrape_days():
    r = requests.get(f"https://github.com/users/{USER}/contributions", headers=UA, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    tips = {t.get("for"): t.get_text(" ", strip=True) for t in soup.find_all("tool-tip")}
    days = []
    for td in soup.select("td.ContributionCalendar-day[data-date]"):
        tip = tips.get(td.get("id"), "")
        m = re.match(r"([\d,]+)\s+contribution", tip)
        days.append({
            "date": td["data-date"],
            "count": int(m.group(1).replace(",", "")) if m else 0,
            "level": int(td.get("data-level") or 0),
        })
    if not days:
        sys.exit("no calendar cells found: GitHub's markup may have changed")
    return sorted(days, key=lambda d: d["date"])


def runs(days):
    """(length, start, end) of every unbroken run of active days."""
    out, start = [], None
    for i, d in enumerate(days + [{"count": 0}]):
        if d["count"] and start is None:
            start = i
        elif not d["count"] and start is not None:
            out.append((i - start, days[start]["date"], days[i - 1]["date"]))
            start = None
    return out


def summarise(days):
    all_runs = runs(days)
    longest = max(all_runs, default=(0, None, None))
    # The current streak survives an empty "today": the day isn't over yet.
    tail = days[:-1] if days[-1]["count"] == 0 else days
    current = (0, None, None)
    if all_runs and tail and all_runs[-1][2] == tail[-1]["date"]:
        current = all_runs[-1]
    monthly = {}
    for d in days:
        monthly[d["date"][:7]] = monthly.get(d["date"][:7], 0) + d["count"]
    total = sum(d["count"] for d in days)
    active = sum(1 for d in days if d["count"])
    best = max(days, key=lambda d: d["count"])
    return {
        "username": USER,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": total,
        "active_days": active,
        "per_active_day": round(total / active, 1) if active else 0,
        "current_streak": dict(zip(("length", "start", "end"), current)),
        "longest_streak": dict(zip(("length", "start", "end"), longest)),
        "best_day": {"date": best["date"], "count": best["count"]},
        "monthly": [{"month": k, "total": v} for k, v in sorted(monthly.items())],
        "days": days,
    }


# ---- profile / repos -------------------------------------------------------------
def api(path):
    headers = dict(UA, Accept="application/vnd.github+json")
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    r = requests.get(f"https://api.github.com/{path}", headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()


def profile():
    repos = [r for r in api(f"users/{USER}/repos?per_page=100&type=owner") if r["name"] != USER]
    own = [r for r in repos if not r["fork"]]
    langs = set()
    for r in own:
        langs.update(api(f"repos/{USER}/{r['name']}/languages"))
    langs -= {"HTML", "CSS", "Shell", "Dockerfile", "Procfile", "Makefile", "PLpgSQL", "Go Template", "HCL"}
    live = [r["name"] for r in own if r.get("homepage") and "github.com" not in r["homepage"]]
    return {
        "public_repos": len(repos),
        "original_repos": len(own),
        "live": live,
        "languages": sorted(langs),
        "stars": {r["name"]: r["stargazers_count"] for r in repos},
    }


def save(name, obj):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    c = summarise(scrape_days())
    save("contributions.json", c)
    print(f"contributions: {c['total']} total, streak {c['current_streak']['length']}, "
          f"longest {c['longest_streak']['length']}, best day {c['best_day']['count']}")
    try:
        p = profile()
        save("profile.json", p)
        print(f"profile: {p['original_repos']} original repos, {len(p['live'])} live, "
              f"{len(p['languages'])} languages")
    except Exception as e:  # keep the last good profile.json
        print(f"profile fetch failed, keeping previous data: {e}", file=sys.stderr)
