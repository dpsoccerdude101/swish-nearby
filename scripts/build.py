
import json, re, html as H, time, urllib.parse, urllib.request, os, datetime

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
OUT = "/tmp/swish"; os.makedirs(OUT, exist_ok=True)
CACHE = os.path.join(OUT, "geo_cache.json")
geo = json.load(open(CACHE)) if os.path.exists(CACHE) else {}

def post(fields):
    data = urllib.parse.urlencode(fields, doseq=True).encode()
    req = urllib.request.Request("https://swishtournaments.com/wp-admin/admin-ajax.php", data=data,
        headers={"User-Agent": UA, "X-Requested-With": "XMLHttpRequest",
                 "Referer": "https://swishtournaments.com/tournaments/",
                 "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return (json.load(r).get("data") or {}).get("html", "")

base = {"action":"filter_tournaments","all":"1","formData[search]":"","formData[rangeAmount]":"",
        "formData[startsFrom]":"999","formData[order]":"meta_value|ASC|start_date"}
html_all = post(base)
items = re.findall(r'tournament-previews__item(.*?)(?=tournament-previews__item|$)', html_all, re.S)

def grab(pat, s):
    m = re.search(pat, s, re.S)
    return H.unescape(re.sub(r'\s+', ' ', m.group(1))).strip() if m else None
def detag(s):
    return H.unescape(re.sub(r'<[^>]+>', '', s or '')).replace('\xa0', ' ').strip()

MONTHS = {m:i for i,m in enumerate(["January","February","March","April","May","June","July","August","September","October","November","December"],1)}
ABBR = {m[:3].lower():i for m,i in MONTHS.items()}

def parse_dates(txt):
    if not txt: return None, None
    t = re.sub(r'\s+', ' ', txt.replace('\u2013', '-')).strip()
    years = re.findall(r'(20\d\d)', t)
    year = int(years[-1]) if years else None
    parts = re.split(r'\s-\s', t)
    def month_day(s):
        m = re.search(r'([A-Za-z]{3,9})\.?\s*(\d{1,2})', s)
        if not m: return None, None
        return (ABBR.get(m.group(1)[:3].lower()) or MONTHS.get(m.group(1).capitalize())), int(m.group(2))
    m1, d1 = month_day(parts[0])
    if not m1 or not year: return None, None
    start = datetime.date(year, m1, d1); end = start
    if len(parts) > 1:
        p2 = parts[1]
        m2, d2 = month_day(p2)
        if not m2:
            d = re.search(r'(\d{1,2})', p2)
            if d: m2, d2 = m1, int(d.group(1))
        if m2 and d2:
            yr = int(re.search(r'(20\d\d)', p2).group(1)) if re.search(r'(20\d\d)', p2) else year
            try:
                cand = datetime.date(yr, m2, d2)
                end = cand if cand >= start else start
            except ValueError:
                end = start
    return start.isoformat(), end.isoformat()

def geocode(query, fallback=None):
    key = query
    if key in geo and geo[key]: return geo[key]
    for q in [query] + ([fallback] if fallback else []):
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "json", "limit": 1})
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "swish-nearby-viewer/1.0 (personal use)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.load(r)
            time.sleep(1.1)
            if res:
                geo[key] = [float(res[0]["lat"]), float(res[0]["lon"])]
                return geo[key]
        except Exception as e:
            print("geo fail", q, e); time.sleep(1.1)
    geo.setdefault(key, None)
    return None

events, seen, places = [], set(), {}
for it in items:
    title = grab(r'tournament-text__title">([^<]+)', it)
    url = grab(r'href="([^"]+)"', it)
    if not title or not url or url in seen: continue
    seen.add(url)
    addr = grab(r'tournament-text__address">([^<]+)', it) or ""
    date_txt = grab(r'tournament-text__start-date"><span>([^<]+)', it)
    pnum = re.findall(r'\$([\d,]+\.\d\d)', detag(grab(r'tournament-text__price">(.*?)</p>', it)))
    players = grab(r'tournament-text__players">([^<]+)', it)
    label = grab(r'tournament-text__label [^"]*">([a-z]+)<', it)
    start, end = parse_dates(date_txt)
    bits = [b.strip() for b in addr.split(",") if b.strip()]
    city = bits[0] if bits else ""
    state = bits[1] if len(bits) > 2 else ""
    country = bits[-1] if bits else ""
    events.append(dict(title=title, url=url, addr=addr, city=city, state=state, country="USA" if country in ("USA","US","Puerto Rico") else country,
                       dateText=date_txt, start=start, end=end,
                       price=float(pnum[0].replace(",", "")) if pnum else None,
                       priceMax=float(pnum[-1].replace(",", "")) if len(pnum) > 1 else None,
                       players=players, type=label,
                       lat=None, lon=None))

for e in events:
    fb = f"{e['city']}, {e['state']}, USA" if e["state"] else None
    ll = geocode(e["addr"], fb)
    if ll: e["lat"], e["lon"] = ll

json.dump(geo, open(CACHE, "w"))
now = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
json.dump({"generated": now, "source": "swishtournaments.com public listings", "events": events},
          open(os.path.join(OUT, "data.json"), "w"), indent=1)
print("events", len(events), "| no price:", sum(1 for e in events if e["price"] is None),
      "| ungeocoded:", sum(1 for e in events if e["lat"] is None), "| no start:", sum(1 for e in events if not e["start"]))
print(json.dumps([e for e in events if e["city"]=="Fairport"][:2], indent=1))
