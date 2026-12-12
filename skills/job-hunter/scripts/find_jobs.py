"""Find remote US jobs matching profile.json, drop scams and already-seen jobs, print JSON.

usage: find_jobs.py ~/job-hunter-data/profile.json ~/job-hunter-data/applied.json queue/<date>/jobs.json
       find_jobs.py --test
Sources: Himalayas, Remotive, Jobicy, RemoteOK APIs + We Work Remotely RSS (all ask for a link back; personal use only).
Dynamite Jobs has no feed (JS-rendered, rate-limits bots), so it is not here.
"""
import functools, html, itertools, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131 Safari/537.36"
US_OK = re.compile(r"\b(us|usa|united states|u\.s\.|north america|americas|anywhere|worldwide)\b", re.I)
SCAM = re.compile(
    r"telegram|whatsapp|signal app|google hangouts|deposit (a |the )?check|cashier'?s check|"
    r"(buy|purchase) (your own )?(equipment|laptop)|starter kit|training fee|registration fee|"
    r"pay (a|the) (fee|deposit)|@(gmail|yahoo|outlook|hotmail)\.com|no experience.{0,40}\$\d{2,3}\s*/\s*h(ou)?r",
    re.I,
)
MAX_OUT = 100  # big enough that a strict final cut still leaves real options
# Roles a customer-support job seeker shouldn't burn slots on; cut here so the pool is spent on fits.
WRONG_LEVEL = re.compile(r"\b(director|vp|vice president|head of|principal|staff|engineer|developer|counsel|architect|"
                         r"account executive|sales)\b", re.I)


@functools.lru_cache(maxsize=None)  # RemoteOK / WWR feeds are fetched once per run, not once per title
def get_raw(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def get(url):
    return json.loads(get_raw(url))


def matches(q, *fields):
    """Every word of the search phrase appears somewhere in the fields (for feeds with no search)."""
    blob = " ".join(fields).lower()
    return all(w in blob for w in q.lower().split())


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


def jobicy(q):
    d = get("https://jobicy.com/api/jobs?" + urllib.parse.urlencode({"count": 50, "geo": "usa", "tag": q}))
    for j in d.get("jobs", []):
        if not matches(q, j["jobTitle"], " ".join(j.get("jobIndustry") or [])):  # its tag filter is loose
            continue
        yield {
            "title": j["jobTitle"], "company": j["companyName"], "url": j["url"], "source": "Jobicy",
            "location": j.get("jobGeo") or "Anywhere",
            "pay_hourly": hourly(float(j["salaryMin"]), j.get("salaryPeriod")) if j.get("salaryMin") else None,
            "pay_text": f"{j.get('salaryMin')}-{j.get('salaryMax')} {j.get('salaryCurrency') or ''}/{j.get('salaryPeriod')}"
            if j.get("salaryMin") else "",
            "description": text(j.get("jobDescription")),
        }


def remoteok(q):
    for j in get("https://remoteok.com/api")[1:]:  # item 0 is the legal notice
        if not matches(q, j.get("position", ""), " ".join(j.get("tags") or [])):
            continue
        yield {
            "title": j["position"], "company": j["company"], "url": j["url"], "source": "RemoteOK",
            "location": j.get("location") or "Anywhere",
            "pay_hourly": hourly(j.get("salary_min"), "annual"),
            "pay_text": f"{j['salary_min']}-{j['salary_max']} USD/year" if j.get("salary_min") else "",
            "description": text(j.get("description")),
        }


def weworkremotely(q):
    for i in ET.fromstring(get_raw("https://weworkremotely.com/remote-jobs.rss")).iter("item"):
        title, cat = i.findtext("title") or "", i.findtext("category") or ""
        if not matches(q, title, cat):
            continue
        company, _, role = title.partition(": ")
        yield {
            "title": role or title, "company": company, "url": i.findtext("link"), "source": "We Work Remotely",
            "location": " ".join(filter(None, [i.findtext("region"), i.findtext("country")])) or "Anywhere",
            "pay_hourly": None, "pay_text": "",
            "description": text(i.findtext("description")),
        }


SOURCES = (himalayas, remotive, jobicy, remoteok, weworkremotely)


def keep(job, profile, seen):
    """Return None to keep, or the reason it was dropped."""
    if job["url"] in seen:
        return "seen"
    if not US_OK.search(job["location"]):
        return "not US"
    if WRONG_LEVEL.search(job["title"]):
        return "wrong level"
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
    out, dropped = {src.__name__: [] for src in SOURCES}, {}
    for q in profile.get("wanted_titles", []):
        for source in SOURCES:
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
                job["description"] = job["description"][:1200]  # Claude opens the full post only for the shortlist
                out[source.__name__].append(job)
    print("kept", {k: len(v) for k, v in out.items()}, "dropped", dropped, file=sys.stderr)
    # take from each source in turn so one big feed can't crowd out the rest
    out = [j for row in itertools.zip_longest(*out.values()) for j in row if j]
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
    assert keep({**base, "title": "Director, Customer Support"}, p, set()) == "wrong level"
    assert keep({**base, "title": "Customer Support Engineer"}, p, set()) == "wrong level"
    assert hourly(41600, "annual") == 20.0 and hourly(22, "hourly") == 22.0 and hourly(3460, "monthly") == 20.0
    assert matches("customer support", "Customer Support Rep", "") and not matches("data entry", "Data Analyst", "")
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        _test()
    elif len(sys.argv) == 4:
        main(*sys.argv[1:])
    else:
        sys.exit(__doc__)
