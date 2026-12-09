"""Laufende ISS-Livestreams auf YouTube ermitteln.

YouTube vergibt für Dauerstreams immer wieder neue Video-Kennungen; beendete Streams werden privat.
Ein fest eingetragener Link im Kamerafenster zeigt deshalb nach einiger Zeit „privates Video“. Dieser
Dienst liest die öffentlichen Stream-Seiten der Kanäle (ohne API-Schlüssel), sucht darin die gerade
laufenden Streams und liefert sie dem Dashboard als /__streams:

    {"fetched": <ms>, "streams": [{"channel": "NASA", "channelName": "nasa", "channelId": "UC...",
                                   "id": "<11 Zeichen>", "title": "..."}], "errors": {...},
     "checked": ["nasa", ...]}

Quellen (v1.16, geprüft am 11.11.2026 im Browser):
  - Sen: zuerst die öffentliche Inhalts-Schnittstelle von sen.com (api.sen.com/content/public/live, JSON,
    Feld youtubeId; dieselbe Abfrage, mit der sen.com/live seinen Spieler füllt). Fällt sie aus, die
    YouTube-Stream-Seite des Kanals.
  - NASA: die YouTube-Stream-Seite des Kanals. NASA selbst verweist für die Stationsbilder nur auf YouTube
    (nasa.gov/live, „Space Station Views“); NASA+ hat keinen Dauerstream der Station.

v1.29.4 (09.12.2026): Stream-Kennungen wechseln, und ein einzelner Weg kann still nichts mehr liefern. Je Kanal
werden deshalb mehrere öffentliche Seiten gelesen und vereinigt:
  - die Stream-Seite des Kanals (@kanal/streams),
  - die Live-Seite des Kanals (/channel/<id>/live): YouTube zeigt dort den gerade laufenden Hauptstream,
    seine Kennung steht im canonical-Link,
  - für NASA die Playlist „Space Station Views“, auf die nasa.gov/live verweist (laufende Einträge).
Ein Kanal, für den kein Weg einen laufenden Stream liefert, gilt als Fehler; seine zuletzt gefundenen Streams
bleiben dann stehen. Kanäle mit Treffer stehen in "checked": das Kamerafenster verwirft für sie zuletzt
geprüfte Kennungen, die nicht mehr laufen, statt sie abzuspielen („Video nicht verfügbar“).

Die Seiten sind kein stabiles Format. Schlägt das Auslesen fehl, bleibt die Liste leer und das
Kamerafenster nutzt die zuletzt geprüften Streams, die Kanal-Einbettung oder einen eigenen Link.
"""
import json, logging, os, re, threading, time, urllib.request

log = logging.getLogger("streams")
CHANNELS = {   # Kurzname: (Anzeigename, Stream-Seite)
    "nasa": ("NASA", "https://www.youtube.com/@NASA/streams"),
    "sen": ("Sen", "https://www.youtube.com/@sen/streams"),
}
CHANNEL_IDS = {"nasa": "UCLA_DiR1FfKNvjuUpBHmylQ", "sen": "UCkvW_7kp9LJrztmgA4q4bJQ"}
PLAYLISTS = {"nasa": "https://www.youtube.com/playlist?list=PL2aBZuCeDwlQMf6xMgQAUAY_nbHAgW5jz"}
SEN_API = "https://api.sen.com/content/public/live"
RELEVANT = re.compile(r"space station|\biss\b|earth|spacetv|4k", re.I)
REFRESH = 1800          # s
RETRY = 300             # s nach einem Fehler
MIN_GAP = 60            # s: frühestens so oft auf Anforderung neu lesen (Spielerfehler im Kamerafenster)


def _get(url, timeout=20):
    """Seite holen. Das Cookie beantwortet die Einwilligungsabfrage, auf die YouTube Anfragen aus der EU umleitet."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ISS-Shadow)", "Accept-Language": "en",
                                                "Cookie": "SOCS=CAI; CONSENT=YES+1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(6_000_001)
    if len(raw) > 6_000_000:
        raise ValueError("response too large")
    return raw.decode("utf-8", "replace")


def _text(node):
    """Titeltext aus den Varianten, die YouTube verwendet (runs, simpleText, content)."""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        if "runs" in node:
            return "".join(r.get("text", "") for r in node["runs"])
        return node.get("simpleText") or node.get("content") or ""
    return ""


def _walk(node):
    """Alle Wörterbücher eines JSON-Baums durchlaufen."""
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def live_streams(html):
    """Laufende Streams aus dem HTML einer Stream-Seite: [(id, titel)], dazu die Kanal-Kennung.

    Gelesen wird das eingebettete ytInitialData. Ein Eintrag gilt als laufend, wenn er als LIVE
    gekennzeichnet ist (Stil LIVE bzw. BADGE_STYLE_TYPE_LIVE_NOW) und keine Startzeit in der Zukunft trägt.
    """
    m = re.search(r"ytInitialData\s*=\s*(\{.*?\})\s*;\s*</script>", html, re.S)
    if not m:
        raise ValueError("no ytInitialData in page")
    data = json.loads(m.group(1))
    cid = re.search(r'"(?:externalId|browseId|channelId)":\s*"(UC[\w-]{22})"', html)
    out, seen = [], set()
    for d in _walk(data):
        r = d.get("videoRenderer") or d.get("gridVideoRenderer") or d.get("playlistVideoRenderer")
        if isinstance(r, dict) and r.get("videoId"):
            blob = json.dumps(r)
            live = '"style": "LIVE"' in blob or "BADGE_STYLE_TYPE_LIVE_NOW" in blob
            vid, title = r["videoId"], _text(r.get("title"))
        else:
            r = d.get("lockupViewModel")
            if not (isinstance(r, dict) and r.get("contentId") and r.get("contentType", "").endswith("VIDEO")):
                continue
            blob = json.dumps(r)
            live = "THUMBNAIL_OVERLAY_BADGE_STYLE_LIVE" in blob or "BADGE_STYLE_TYPE_LIVE_NOW" in blob
            vid = r["contentId"]
            title = _text((r.get("metadata", {}).get("lockupMetadataViewModel", {}) or {}).get("title"))
        if live and "upcomingEventData" not in blob and vid not in seen and re.fullmatch(r"[\w-]{11}", vid):
            seen.add(vid); out.append((vid, title))
    return out, (cid.group(1) if cid else "")


def channel_live(html):
    """Laufender Hauptstream von der Live-Seite eines Kanals (/channel/<id>/live): [(id, titel)].

    Läuft ein Stream, liefert YouTube dort die Wiedergabeseite; ihr canonical-Link nennt die Kennung und die
    Seite trägt "isLiveNow":true oder (videoDetails) "isLive":true. Läuft keiner, kommt die Kanalseite ohne Wiedergabe-Link.
    """
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([\w-]{11})"', html)
    if not m:
        raise ValueError("live page: no running stream")
    # isLiveNow steht nicht immer in der Seite (09.12.2026: fehlte); videoDetails trägt dann "isLive":true.
    if not re.search(r'"isLive(?:Now)?"\s*:\s*true', html):
        raise ValueError("live page: video is not live")
    t = re.search(r'<meta name="title" content="([^"]*)"', html) or re.search(r'<title>([^<]*?)(?: - YouTube)?</title>', html)
    title = (t.group(1) if t else "").replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"')
    return [(m.group(1), title)]


def sen_live(text):
    """Laufender Sen-Stream aus der Antwort von api.sen.com: [(id, titel)].

    Die Antwort beschreibt die Seite sen.com/live als Knoten; der Spielerknoten trägt die YouTube-Kennung
    unter content.video.youtubeId. Gesucht wird jedes Feld youtubeId, damit eine umgebaute Knotenliste
    nicht sofort bricht.
    """
    data = json.loads(text)
    if isinstance(data, dict) and data.get("success") is False:
        raise ValueError("sen api: success false")
    tags = ((data.get("data") or {}).get("metadata") or {}).get("tags") or {} if isinstance(data, dict) else {}
    title = tags.get("og:title") or "Sen 4K livestream from the ISS"
    out = []
    for d in _walk(data):
        vid = d.get("youtubeId")
        if isinstance(vid, str) and re.fullmatch(r"[\w-]{11}", vid) and vid not in [v for v, _ in out]:
            out.append((vid, title))
    if not out:
        raise ValueError("sen api: no youtubeId")
    return out


class StreamService:
    """Hält die Liste der laufenden Streams aktuell (Hintergrund-Thread) und liefert sie als snapshot()."""

    def __init__(self, get=_get, cache_dir=None):
        self.get = get; self.lock = threading.Lock(); self.wake = threading.Event()
        self.streams = []; self.errors = {}; self.checked = []; self.fetched = 0; self.saved = 0
        # Zuletzt gefundene Kennungen überdauern einen Neustart (v1.29.6): ist YouTube beim Start nicht
        # erreichbar, nutzt das Kamerafenster sie statt der fest eingetragenen KNOWN_STREAMS.
        self.cache = os.path.join(cache_dir, "streams.json") if cache_dir else None
        if self.cache and os.path.exists(self.cache):
            try:
                with open(self.cache, encoding="utf-8") as f:
                    d = json.load(f)
                self.streams = [s for s in d.get("streams", []) if isinstance(s, dict) and re.fullmatch(r"[\w-]{11}", str(s.get("id", "")))]
                self.saved = float(d.get("saved", 0))
            except Exception as e:  # noqa: BLE001
                log.info("stream cache unreadable: %s", e)

    def request_refresh(self):
        """Sofort neu lesen (das Kamerafenster meldet einen Spielerfehler), höchstens alle MIN_GAP Sekunden."""
        if time.time() - self.fetched >= MIN_GAP:
            self.wake.set()

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="streams").start()

    def snapshot(self):
        with self.lock:
            return {"fetched": int(self.fetched * 1000), "saved": int(self.saved * 1000), "streams": list(self.streams), "errors": dict(self.errors),
                    "checked": list(self.checked)}

    def channel_streams(self, key):
        """Alle Wege für einen Kanal lesen, Treffer vereinigen: ([(id, titel)], kanal-id, [fehler])."""
        name, url = CHANNELS[key]
        cid, found, errs = CHANNEL_IDS.get(key, ""), [], []

        def add(items):
            for vid, title in items:
                if vid not in [v for v, _ in found]:
                    found.append((vid, title))
        if key == "sen":
            try:
                add(sen_live(self.get(SEN_API)))
            except Exception as e:  # noqa: BLE001 - dann die YouTube-Seiten
                errs.append(f"api: {e}")
        if not found:
            try:
                items, c = live_streams(self.get(url)); add(items); cid = cid or c
                if not items:
                    errs.append("streams page: nothing live")
            except Exception as e:  # noqa: BLE001
                errs.append(f"streams page: {e}")
        if key in PLAYLISTS:
            try:
                items, _ = live_streams(self.get(PLAYLISTS[key])); add(items)
            except Exception as e:  # noqa: BLE001
                errs.append(f"playlist: {e}")
        if cid:
            try:
                add(channel_live(self.get(f"https://www.youtube.com/channel/{cid}/live")))
            except Exception as e:  # noqa: BLE001
                errs.append(f"live page: {e}")
        return found, cid, errs

    def refresh(self):
        """Alle Kanäle einmal lesen. Gibt True zurück, wenn jeder Kanal mindestens einen laufenden Stream lieferte."""
        with self.lock:
            prev = list(self.streams)
        streams, errors, checked = [], {}, []
        for key, (name, _url) in CHANNELS.items():
            try:
                found, cid, errs = self.channel_streams(key)
            except Exception as e:      # noqa: BLE001 - jede Ursache (Netz, Format) soll nur protokolliert werden
                found, cid, errs = [], CHANNEL_IDS.get(key, ""), [str(e)]
            if found:
                # Streams zur Station zuerst; fremde Übertragungen des Kanals (Starts, Pressekonferenzen) danach.
                found.sort(key=lambda s: 0 if RELEVANT.search(s[1]) else 1)
                streams += [{"channel": name, "channelName": key, "channelId": cid, "id": vid, "title": title} for vid, title in found]
                checked.append(key)
                if errs:
                    log.info("%s: %s", key, "; ".join(errs))
            else:
                errors[key] = "; ".join(errs)[:300] or "no live stream found"
                # Letzte gute Liste dieses Kanals behalten.
                streams += [s for s in prev if s.get("channelName") == key]
        with self.lock:
            self.streams = streams
            self.errors = errors; self.checked = checked; self.fetched = time.time()
        if checked and self.cache:
            try:
                os.makedirs(os.path.dirname(self.cache), exist_ok=True)
                tmp = self.cache + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"saved": time.time(), "streams": streams}, f)
                os.replace(tmp, self.cache); self.saved = time.time()
            except OSError as e:
                log.info("stream cache not written: %s", e)
        log.info("live streams: %d found%s", len(streams), f", errors: {errors}" if errors else "")
        return not errors

    def run(self):
        while True:
            ok = False
            try:
                ok = self.refresh()
            except Exception:           # noqa: BLE001
                log.exception("stream refresh failed")
            self.wake.wait(REFRESH if ok else RETRY); self.wake.clear()
