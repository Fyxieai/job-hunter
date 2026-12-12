"""Find remote US jobs matching profile.json, drop scams and already-seen jobs, print JSON.

usage: find_jobs.py ~/job-hunter-data/profile.json ~/job-hunter-data/applied.json queue/<date>/jobs.json
       find_jobs.py --test
Sources: Himalayas and Remotive public APIs (both ask for a link back; this is personal use only).
"""
import html, json, os, re, sys, urllib.parse, urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131 Safari/537.36"
US_OK = re.compile(r"\b(us|usa|united states|u\.s\.|north america|americas|anywhere|worldwide)\b", re.I)
SCAM = re.compile(
    r"telegram|whatsapp|signal app|google hangouts|deposit (a |the )?check|cashier'?s check|"
    r"(buy|purchase) (your own )?(equipment|laptop)|starter kit|training fee|registration fee|"
    r"pay (a|the) (fee|deposit)|@(gmail|yahoo|outlook|hotmail)\.com|no experience.{0,40}\$\d{2,3}\s*/\s*h(ou)?r",
    re.I,
)
MAX_OUT = 40


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def hourly(amount, period):
    if not amount:
        return None
    per = {"ann": 2080, "yea": 2080, "mon": 173, "wee": 40, "day": 8}.get((period or "annual").lower()[:3], 1)
    return round(amount / per, 2)


def himalayas(q):
    d = get("https://himalayas.app/jobs/api/search?" + urllib.parse.urlencode({"q": q, "country": "US"}))
    for j in d.get("jobs", []):
        yield {
            "title": j["title"], "company": j["companyName"], "url": j["applicationLink"], "source": "Himalayas",
            "location": ", ".join(j.get("locationRestrictions") or ["Anywhere"]),
            "pay_hourly": hourly(j.get("minSalary"), j.get("salaryPeriod")),
            "pay_text": f"{j.get('minSalary')}-{j.get('maxSalary')} {j.get('currency') or ''}/{j.get('salaryPeriod')}"
            if j.get("minSalary") else "",
            "description": text(j.get("description")),
        }


def remotive(q):
    d = get("https://remotive.com/api/remote-jobs?" + urllib.parse.urlencode({"search": q, "limit": 50}))
    for j in d.get("jobs", []):
        yield {
            "title": j["title"], "company": j["company_name"], "url": j["url"], "source": "Remotive",
            "location": j.get("candidate_required_location") or "Anywhere",
            "pay_hourly": None, "pay_text": j.get("salary") or "",  # free text; Claude reads it
            "description": text(j.get("description")),
        }


def keep(job, profile, seen):
    """Return None to keep, or the reason it was dropped."""
    if job["url"] in seen:
        return "seen"
    if not US_OK.search(job["location"]):
        return "not US"
    blob = (job["title"] + " " + job["description"]).lower()
    if any(a.lower() in blob for a in profile.get("avoid", [])):
        return "avoid keyword"
    if job["pay_hourly"] is not None and job["pay_hourly"] < profile.get("min_hourly", 0):
        return "pay too low"
    if SCAM.search(job["description"]):
        return "scam signal"
    return None


def main(profile_path, applied_path, out_path):
    profile = json.load(open(profile_path))
    try:
        seen = set(json.load(open(applied_path)))
    except FileNotFoundError:
        seen = set()
    out, dropped = [], {}
    for q in profile.get("wanted_titles", []):
        for source in (himalayas, remotive):
            try:
                jobs = list(source(q))
            except Exception as e:  # one dead source shouldn't kill the run
                print(f"warn: {source.__name__} '{q}': {e}", file=sys.stderr)
                continue
            for job in jobs:
                why = keep(job, profile, seen)
                if why:
                    dropped[why] = dropped.get(why, 0) + 1
                    continue
                seen.add(job["url"])
                job["description"] = job["description"][:3000]
                out.append(job)
    print(f"kept {len(out)}, dropped {dropped}", file=sys.stderr)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    json.dump(out[:MAX_OUT], open(out_path, "w"), indent=1)


def _test():
    p = {"avoid": ["cold calling"], "min_hourly": 18}
    base = {"title": "Support Rep", "url": "u1", "location": "United States", "pay_hourly": 20, "description": "Help customers."}
    assert keep(base, p, set()) is None
    assert keep(base, p, {"u1"}) == "seen"
    assert keep({**base, "location": "Europe only"}, p, set()) == "not US"
    assert keep({**base, "description": "Lots of cold calling"}, p, set()) == "avoid keyword"
    assert keep({**base, "pay_hourly": 15}, p, set()) == "pay too low"
    assert keep({**base, "description": "Interview on Telegram, we mail you a check to deposit"}, p, set()) == "scam signal"
    assert keep({**base, "description": "email hr.team@gmail.com"}, p, set()) == "scam signal"
    assert hourly(41600, "annual") == 20.0 and hourly(22, "hourly") == 22.0 and hourly(3460, "monthly") == 20.0
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        _test()
    elif len(sys.argv) == 4:
        main(*sys.argv[1:])
    else:
        sys.exit(__doc__)
