"""USGS / NOAA extras for the wire (12/11): the two sources that are JSON, not RSS/Atom.
Each fetcher is failure-isolated: it returns (items, error). Any problem gives ([], "message") and never raises, so the rest
of the run is untouched. Items have the same shape read_feed() returns: title, url, source, cls, pub.
Event page URLs (USGS notice pages, NOAA gauge pages) are kept as the item link: ShakeMaps and photos live there."""
import json
import re
from datetime import datetime

VOLCANO_URL = "https://volcanoes.usgs.gov/hans-public/api/volcano/getElevatedVolcanoes"
GAUGE_URL = ("https://mapservices.weather.noaa.gov/eventdriven/rest/services/water/riv_gauges/MapServer/0/query"
             "?where=status%20IN%20(%27moderate%27,%27major%27)"
             "&outFields=gaugelid,location,waterbody,state,status,observed,units,obstime&returnGeometry=false&f=json")
MAX_VOLCANO = 6
MAX_GAUGES = 8
NOT_A_RIVER = re.compile(r"\b(tide|tidal|lake|bay|ocean|sound|harbor|gulf|channel)\b", re.I)


def volcanoes(fetch, now):
    try:
        data = json.loads(fetch(VOLCANO_URL, timeout=20))
        out = []
        for v in data:
            url = v.get("notice_url") or ""
            if not url.startswith("http") or not v.get("volcano_name"):
                continue
            title = (f"Volcano alert: {v['volcano_name']} at {v.get('color_code', '?')}/{v.get('alert_level', '?')} "
                     f"({v.get('obs_fullname', 'USGS')}, notice {str(v.get('sent_utc', ''))[:10]})")
            out.append({"title": title, "url": url, "source": "USGS elevated volcanoes", "cls": "official", "pub": now})
        return out[:MAX_VOLCANO], None
    except Exception as e:
        return [], f"USGS elevated volcanoes: {str(e)[:80]}"


def river_floods(fetch, now):
    try:
        data = json.loads(fetch(GAUGE_URL, timeout=20))
        rows = [f["attributes"] for f in data.get("features", [])]
        rows = [a for a in rows if a.get("gaugelid") and a.get("location") and a.get("waterbody")
                and not NOT_A_RIVER.search(a["waterbody"]) and not NOT_A_RIVER.search(a["location"])]
        rows.sort(key=lambda a: a.get("status") != "major")   # major first (stable)
        out = []
        for a in rows[:MAX_GAUGES]:
            lvl = f", {a['observed']} {a.get('units', 'ft')}" if a.get("observed") not in (None, "", "-999") else ""
            title = f"River at {a['status']} flood stage: {a['waterbody']} at {a['location']}, {a.get('state', '')}{lvl} (NOAA gauge {a['gaugelid']})"
            out.append({"title": title, "url": "https://water.noaa.gov/gauges/" + a["gaugelid"].lower(), "source": "NOAA river gauges",
                        "cls": "official", "pub": now})
        return out, None
    except Exception as e:
        return [], f"NOAA river gauges: {str(e)[:80]}"
