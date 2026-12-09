"""Prüft das Auslesen laufender Livestreams aus YouTube-Stream-Seiten (streams.py) an nachgebildeten Seiten."""
import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
import streams


def page(items, channel="UCLA_DiR1FfKNvjuUpBHmylQ"):
    data = {"metadata": {"channelMetadataRenderer": {"externalId": channel}}, "contents": {"tabs": [{"richGrid": {"contents": items}}]}}
    return "<html><script>var ytInitialData = " + json.dumps(data) + ";</script></html>"


def video(vid, title, live=False, upcoming=False):
    r = {"videoId": vid, "title": {"runs": [{"text": title}]},
         "thumbnailOverlays": [{"thumbnailOverlayTimeStatusRenderer": {"style": "LIVE" if live or upcoming else "DEFAULT"}}]}
    if upcoming:
        r["upcomingEventData"] = {"startTime": "1799999999"}
    return {"richItemRenderer": {"content": {"videoRenderer": r}}}


def lockup(vid, title, live=False):
    badge = [{"thumbnailBadgeViewModel": {"badgeStyle": "THUMBNAIL_OVERLAY_BADGE_STYLE_LIVE" if live else "THUMBNAIL_OVERLAY_BADGE_STYLE_DEFAULT"}}]
    return {"lockupViewModel": {"contentId": vid, "contentType": "LOCKUP_CONTENT_TYPE_VIDEO", "contentImage": {"badges": badge},
                                "metadata": {"lockupMetadataViewModel": {"title": {"content": title}}}}}


def sen_api(vid="fO9e9jnhYK8"):
    """Aufbau der Antwort von api.sen.com/content/public/live (gekürzt, Stand 11.11.2026)."""
    return json.dumps({"success": True, "metadata": {"nextCursor": None, "count": 0},
                       "data": {"metadata": {"tags": {"og:title": "Livestream from Space - ISS"}, "ttl": 5, "templateId": "videos"},
                                "nodes": [{"id": "x-embed", "type": "VideoEmbed",
                                           "content": {"video": {"url": "https://www.youtube-nocookie.com/embed/" + vid, "youtubeId": vid}}},
                                          {"id": "x-details", "type": "VideoDetails", "content": {}}]}})


class StreamsTest(unittest.TestCase):
    def test_sen_api(self):
        self.assertEqual(streams.sen_live(sen_api()), [("fO9e9jnhYK8", "Livestream from Space - ISS")])
        with self.assertRaises(ValueError):
            streams.sen_live(json.dumps({"success": True, "data": {"nodes": []}}))

    def test_sen_api_first_then_youtube_page(self):
        calls = []

        def get(url):
            calls.append(url)
            if url == streams.SEN_API:
                return sen_api()
            raise OSError("offline")
        sv = streams.StreamService(get=get); sv.refresh(); snap = sv.snapshot()
        sen = [s for s in snap["streams"] if s["channelName"] == "sen"]
        self.assertEqual([(s["id"], s["channelId"]) for s in sen], [("fO9e9jnhYK8", "UCkvW_7kp9LJrztmgA4q4bJQ")])
        self.assertNotIn("sen", snap["errors"])
        self.assertNotIn(streams.CHANNELS["sen"][1], calls)

        # Schnittstelle gestört: dann die YouTube-Stream-Seite des Kanals.
        def get2(url):
            if url == streams.SEN_API:
                return "<html>Bad gateway</html>"
            if "@sen" in url:
                return page([lockup("eeeeeeeeeee", "Live 4K video of Earth and space", live=True)], channel="UCkvW_7kp9LJrztmgA4q4bJQ")
            raise OSError("offline")
        sv = streams.StreamService(get=get2); sv.refresh()
        self.assertEqual([s["id"] for s in sv.snapshot()["streams"]], ["eeeeeeeeeee"])


    def test_live_only(self):
        html = page([video("aaaaaaaaaaa", "Old spacewalk"), video("bbbbbbbbbbb", "Live Video from the International Space Station (Official NASA Stream)", live=True),
                     video("ccccccccccc", "Moon Base Update", upcoming=True), lockup("ddddddddddd", "Live High-Definition Views from the ISS", live=True)])
        found, cid = streams.live_streams(html)
        self.assertEqual([v for v, _ in found], ["bbbbbbbbbbb", "ddddddddddd"])
        self.assertEqual(cid, "UCLA_DiR1FfKNvjuUpBHmylQ")
        self.assertIn("International Space Station", found[0][1])

    def test_service_orders_station_streams_first_and_survives_errors(self):
        pages = {"NASA": page([video("xxxxxxxxxxx", "Launch coverage", live=True), video("yyyyyyyyyyy", "Live Video from the International Space Station", live=True)])}

        def get(url):
            if "@NASA" in url:
                return pages["NASA"]
            raise OSError("offline")
        sv = streams.StreamService(get=get)
        self.assertFalse(sv.refresh())
        snap = sv.snapshot()
        self.assertEqual([s["id"] for s in snap["streams"]], ["yyyyyyyyyyy", "xxxxxxxxxxx"])
        self.assertIn("sen", snap["errors"])
        # Ein späterer Fehlschlag verwirft die letzte gute Liste nicht.
        pages["NASA"] = "<html>consent wall</html>"
        sv.refresh()
        self.assertEqual(len(sv.snapshot()["streams"]), 2)

    def test_channel_live_page(self):
        html = ('<html><head><title>Live Video from the ISS - YouTube</title><meta name="title" content="Live Video from the ISS &amp; more">'
                '<link rel="canonical" href="https://www.youtube.com/watch?v=zzzzzzzzzzz"></head><script>{"isLiveNow":true}</script></html>')
        self.assertEqual(streams.channel_live(html), [("zzzzzzzzzzz", "Live Video from the ISS & more")])
        with self.assertRaises(ValueError):   # beendeter Stream: Wiedergabeseite, aber nicht live
            streams.channel_live(html.replace('"isLiveNow":true', '"isLiveNow":false'))
        # 09.12.2026: Seite ohne isLiveNow, nur videoDetails.isLive
        self.assertEqual(streams.channel_live(html.replace('"isLiveNow":true', '"isLive":true'))[0][0], "zzzzzzzzzzz")
        with self.assertRaises(ValueError):   # kein Stream: Kanalseite
            streams.channel_live('<link rel="canonical" href="https://www.youtube.com/channel/UCLA_DiR1FfKNvjuUpBHmylQ">')

    def test_sources_are_merged_and_checked(self):
        """Stream-Seite liefert still nichts mehr: Playlist und Live-Seite finden die neuen Kennungen (09.12.2026)."""
        pl = {"playlistVideoRenderer": {"videoId": "hhhhhhhhhhh", "title": {"runs": [{"text": "Live High-Definition Views from the ISS"}]},
                                        "thumbnailOverlays": [{"thumbnailOverlayTimeStatusRenderer": {"style": "LIVE"}}]}}
        ended = {"playlistVideoRenderer": {"videoId": "ooooooooooo", "title": {"runs": [{"text": "Live Video from the ISS (ended)"}]},
                                           "thumbnailOverlays": [{"thumbnailOverlayTimeStatusRenderer": {"style": "DEFAULT"}}]}}
        live = ('<link rel="canonical" href="https://www.youtube.com/watch?v=lllllllllll">'
                '<meta name="title" content="Live Video from the International Space Station">"isLiveNow":true')

        def get(url):
            if "@NASA" in url:
                return page([video("aaaaaaaaaaa", "Old spacewalk")])
            if url == streams.PLAYLISTS["nasa"]:
                return page([pl, ended])
            if url.endswith("UCLA_DiR1FfKNvjuUpBHmylQ/live"):
                return live
            raise OSError("offline")
        sv = streams.StreamService(get=get); sv.refresh(); snap = sv.snapshot()
        self.assertEqual(sorted(s["id"] for s in snap["streams"]), ["hhhhhhhhhhh", "lllllllllll"])
        self.assertEqual(snap["checked"], ["nasa"])
        self.assertIn("sen", snap["errors"]); self.assertNotIn("nasa", snap["errors"])

    def test_cache_survives_restart(self):
        """Gefundene Kennungen werden gespeichert und nach einem Neustart ohne Netz weiter geliefert (v1.29.6)."""
        import tempfile
        d = tempfile.mkdtemp()

        def get(url):
            if "@NASA" in url:
                return page([video("nnnnnnnnnnn", "Live Video from the International Space Station", live=True)])
            raise OSError("offline")
        sv = streams.StreamService(get=get, cache_dir=d); sv.refresh()
        self.assertTrue(os.path.exists(os.path.join(d, "streams.json")))

        def offline(url):
            raise OSError("offline")
        sv2 = streams.StreamService(get=offline, cache_dir=d)
        self.assertEqual([s["id"] for s in sv2.snapshot()["streams"]], ["nnnnnnnnnnn"])
        sv2.refresh()   # alles offline: der Cache bleibt stehen
        self.assertEqual([s["id"] for s in sv2.snapshot()["streams"]], ["nnnnnnnnnnn"])
        self.assertGreater(sv2.snapshot()["saved"], 0)

    def test_request_refresh_rate_limited(self):
        sv = streams.StreamService(get=lambda u: (_ for _ in ()).throw(OSError("x")))
        sv.request_refresh(); self.assertTrue(sv.wake.is_set()); sv.wake.clear()
        sv.refresh(); sv.request_refresh(); self.assertFalse(sv.wake.is_set())


if __name__ == "__main__":
    unittest.main()
