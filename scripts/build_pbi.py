#!/usr/bin/env python3
"""Second source: pickleballindex.com state listings -> JSON-LD Event pages.

Swish only lists events Swish hosts. Pickleball Index aggregates the rest
(pickleballtournaments.com, pickleballbrackets.com, APA, PPA and club events),
and every event page carries schema.org/Event JSON-LD with startDate and
geo coordinates, which is everything the viewer needs.

Output: pbi_events.json  [{title,url,addr,city,state,start,end,lat,lon,src}]
Cache:  pbi_cache.json   {slug: {...,fetched}} so reruns only fetch new pages.
"""
import json, os, re, sys, time, urllib.request, urllib.error

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/141.0 Safari/537.36")
STATES = ["new-york", "pennsylvania", "ohio", "new-jersey", "vermont",
          "massachusetts", "connecticut", "ontario"]
OUT = "pbi_events.json"
CACHE = "pbi_cache.json"


def fetch(url, tries=3):
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return urllib.request.urlopen(req, timeout=30).read().decode("utf8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 + a * 3)
        except Exception:
            time.sleep(2 + a * 3)
    return None


def ld_json(html, want):
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        s = m.group(1)
        if '"' + want + '"' not in s:
            continue
        try:
            return json.loads(s)
        except Exception:
            continue
    return None


def state_events(slug):
    h = fetch("https://pickleballindex.com/%s/tournaments" % slug)
    if not h:
        return []
    # the JSON-LD ItemList is capped at 20; the page body carries all of them
    urls = ["https://pickleballindex.com" + u for u in
            dict.fromkeys(re.findall(r'/events/[a-z0-9\-]+', h))]
    return urls


def event(url):
    h = fetch(url)
    if not h:
        return None
    d = ld_json(h, "Event")
    if not d:
        return None
    loc = d.get("location") or {}
    addr = (loc.get("address") or {})
    geo = (loc.get("geo") or {})
    city = addr.get("addressLocality") or ""
    st = addr.get("addressRegion") or ""
    lat, lon = geo.get("latitude"), geo.get("longitude")
    if lat is None or lon is None:
        return None
    return {
        "title": d.get("name") or "",
        "url": (d.get("offers") or {}).get("url") or url,
        "addr": ", ".join([p for p in [city, st, addr.get("addressCountry", "")] if p]),
        "city": city,
        "state": st,
        "country": addr.get("addressCountry", "US"),
        "dateText": "",
        "start": (d.get("startDate") or "")[:10],
        "end": (d.get("endDate") or d.get("startDate") or "")[:10],
        "price": None,
        "priceMax": None,
        "players": "",
        "type": "tournament",
        "lat": float(lat),
        "lon": float(lon),
        "src": "pbi",
    }


def main():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    urls = []
    for s in STATES:
        got = state_events(s)
        print("  %-16s %d" % (s, len(got)))
        urls += got
        time.sleep(0.6)
    urls = list(dict.fromkeys(urls))
    print("unique event pages:", len(urls))

    out, new = [], 0
    for i, u in enumerate(urls, 1):
        if u in cache:
            ev = cache[u]
        else:
            ev = event(u)
            cache[u] = ev
            new += 1
            time.sleep(0.4)
        if ev:
            out.append(ev)
        if i % 25 == 0:
            print("   %d/%d (new %d)" % (i, len(urls), new))

    json.dump(cache, open(CACHE, "w"))
    json.dump(out, open(OUT, "w"), indent=1)
    print("events with geo:", len(out), "| fetched new:", new)


if __name__ == "__main__":
    main()
