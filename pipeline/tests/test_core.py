"""Known-answer tests for the maths and the guardrails. Run: python -m unittest discover -s tests"""

from __future__ import annotations

import datetime as dt
import unittest

from reelbot import stats
from reelbot.caption import build_caption
from reelbot.recipes import RecipeResult
from reelbot.recipes.climate_then_now import _permutation_p, _verdict
from reelbot.summary import _place
from reelbot.tts import number_to_words, spell_numbers, year_to_words
from reelbot.verify import RecountMismatch, _recount_climate, _recount_weather_days
from reelbot.writer import Package, _numbers, _valid_order, _with_rounding


class Statistics(unittest.TestCase):
    def test_normal_tail(self):
        self.assertAlmostEqual(stats.normal_sf(1.959964), 0.025, places=5)
        self.assertAlmostEqual(stats.normal_sf(0), 0.5, places=9)

    def test_two_proportion_known_answer(self):
        # 50/100 vs 30/100: pooled 0.4, se 0.069282, z 2.8868, two-sided p 0.00389
        t = stats.two_proportion_test(50, 100, 30, 100)
        self.assertAlmostEqual(t.diff, 0.2)
        self.assertAlmostEqual(t.p_value, 0.00389, places=4)
        self.assertAlmostEqual(t.mde, 2.8 * 0.069282, places=4)

    def test_verdicts(self):
        big = stats.two_proportion_test(500, 1000, 300, 1000)
        self.assertEqual(stats.verdict_for_claim(big, +1), ("TRUE", "HIGH"))
        self.assertEqual(stats.verdict_for_claim(big, -1), ("MYTH", "HIGH"))
        tiny = stats.two_proportion_test(5, 10, 4, 10)  # far too little data to say anything
        self.assertEqual(stats.verdict_for_claim(tiny, +1), ("INCONCLUSIVE", "LOW"))

    def test_permutation(self):
        same = [10.0] * 10
        self.assertGreater(_permutation_p(same, same, +1), 0.99)
        self.assertLess(_permutation_p([10.0 + i % 3 for i in range(10)], [30.0 + i % 3 for i in range(10)], +1), 0.001)
        self.assertEqual(_verdict(0.0005, True), ("TRUE", "HIGH"))
        self.assertEqual(_verdict(0.3, True), ("INCONCLUSIVE", "LOW"))


class Voice(unittest.TestCase):
    def test_numbers_read_as_words(self):
        self.assertEqual(number_to_words(1044), "one thousand and forty-four")
        self.assertEqual(number_to_words(3653), "three thousand six hundred and fifty-three")
        self.assertEqual(spell_numbers("it was 37.3 percent"), "it was thirty-seven point three percent")
        self.assertEqual(spell_numbers("from 1986 to 2016"), "from nineteen eighty-six to twenty sixteen")
        self.assertEqual(spell_numbers("the 1980s"), "the nineteen eighties")
        self.assertEqual([year_to_words(y) for y in (2005, 1905, 2000, 1900)],
                         ["two thousand and five", "nineteen oh five", "two thousand", "nineteen hundred"])
        self.assertEqual(spell_numbers("1,044 days"), "one thousand and forty-four days")  # counts aren't years

    def test_currency_abbreviations_and_symbols_said_in_words(self):
        from reelbot.tts import speakable

        self.assertEqual(speakable("Pumped storage Rs 4.7 per kWh, batteries Rs 6.6"),
                         "Pumped storage 4.7 rupees per kilowatt hour, batteries 6.6 rupees")
        self.assertEqual(speakable("Rs 13,505 crore, ₹4.5 crore per MW, $100 million"),
                         "13,505 crore rupees, 4.5 crore rupees per megawatt, 100 million dollars")
        self.assertEqual(speakable("measured in MW"), "measured in megawatts")
        self.assertEqual(speakable("Twitter's CEO sells APIs to AI agents"),
                         "Twitter's see ee oh sells eigh pee eyes to eigh eye agents")  # a lone A isn't "uh"
        self.assertEqual(speakable("NASA & ISRO, NCP-SP"), "NASA and ISRO, en see pee ess pee")
        self.assertEqual(speakable("CareEdge says 2-3 times, ~20%"), "Care Edge says 2 to 3 times, about 20 percent")

    def test_units_read_in_full(self):
        from reelbot.tts import say_units

        self.assertEqual(say_units("The wall is 6.0 m wide. The ISS orbits at 400 km."),
                         "The wall is 6.0 metres wide. The ISS orbits at 400 kilometres.")
        self.assertEqual(say_units("233 ha, 3,000 MW and 4.8 INR/kWh"), "233 hectares, 3,000 megawatts and 4.8 rupees per kilowatt hour")
        self.assertEqual(say_units("60.0 arcsec, 1 km, 19.4× and 35°C"), "60.0 arcseconds, 1 kilometre, 19.4 times and 35 degrees Celsius")
        self.assertEqual(say_units("I'm a ham radio fan, 3 mangoes"), "I'm a ham radio fan, 3 mangoes")  # no unit, no change
        self.assertEqual(say_units("6,570 million kWh a year"), "6,570 million kilowatt hours a year")


class Guardrails(unittest.TestCase):
    def test_number_extraction_and_rounding(self):
        self.assertEqual(_numbers("3,653 days and 37.26%"), {"3653", "37.26"})
        self.assertTrue({"37.3", "37"} <= _with_rounding({"37.26"}))

    def test_caption_sections(self):
        r = RecipeResult(scenes=[], facts={}, sources=["Source A"], verdict="MYTH", confidence="HIGH", summary="",
                         key_numbers=["A: 1%"], method=["step one"], limitations=["limit one"])
        c = build_caption(r, Package("Question?", ["#a", "#b", "#c"]), "TESTED #001")
        for part in ("Question?", "❌ MYTH · high confidence", "How we checked\n→ step one", "Limits\n→ limit one",
                     "Sources: Source A", "#a #b #c"):
            self.assertIn(part, c)

    def test_long_captions_drop_whole_lines_never_the_end(self):
        url = "https://example.org/" + "long-article-path/" * 8
        r = RecipeResult(scenes=[], facts={}, sources=[f"Fact {i}: {url}{i}" for i in range(12)], verdict="TRADE-OFF",
                         confidence="", summary="", key_numbers=["Lost: 233 ha"],
                         method=["Forest per MW = forest_ha / capacity_mw → 0.078 ha/MW"]
                         + [f"Step {i}: a fairly long line explaining one check in plain words, number {i}" for i in range(40)],
                         limitations=["limit one"])
        pkg = Package("Question?", ["#a", "#b"])
        ig = build_caption(r, pkg, "EXPLAINED #001")
        self.assertLessEqual(len(ig), 2200)
        self.assertTrue(ig.endswith("#a #b #science #mythbusting"))  # label and hashtags always survive
        self.assertIn("Sources: example.org", ig)  # site names on Instagram, not 150-character links
        self.assertNotIn("https://", ig)
        yt = build_caption(r, pkg, "EXPLAINED #001", full_links=True)
        self.assertIn(url + "0", yt)  # YouTube keeps the full links
        self.assertIn("Forest per MW: 0.078 ha/MW (calculated)", yt)  # no code in the caption

    def test_youtube_text_has_no_angle_brackets(self):
        from reelbot.publish import _youtube_safe

        self.assertEqual(_youtube_safe("Test: wall < eye limit"), "Test: wall less than eye limit")
        self.assertNotRegex(_youtube_safe("a<b>c"), "[<>]")

    def test_scene_order_rules(self):
        scenes = [{"type": t} for t in ("hook", "counters", "bars", "waffle", "stat", "verdict", "cta")]
        self.assertEqual(_valid_order([0, 2, 1, 4, 3, 5, 6], scenes), [0, 2, 1, 4, 3, 5, 6])  # middle moved
        self.assertEqual(_valid_order([0, 2, 1, 4, 5, 6], scenes), [0, 2, 1, 4, 5, 6])  # waffle dropped
        self.assertIsNone(_valid_order([1, 0, 2, 3, 4, 5, 6], scenes))  # question not first
        self.assertIsNone(_valid_order([0, 1, 2, 3, 4, 6, 5], scenes))  # ending not last
        self.assertIsNone(_valid_order([0, 1, 3, 4, 5, 6], scenes))  # dropped the chart
        self.assertIsNone(_valid_order([0, 1, 2, 5, 6], scenes))  # dropped two scenes

    def test_scene_names_for_review(self):
        scenes = [{"type": "hook"}, {"type": "verdict"}]
        self.assertEqual(_place("scene 1 narration", scenes), "Verdict (voiceover)")
        self.assertEqual(_place("opening", scenes), "Caption first line")


class Recount(unittest.TestCase):
    def _climate_raw(self):
        then_years, now_years = list(range(1980, 1990)), list(range(2016, 2026))
        values = []
        for y in then_years + now_years:
            hot = 10 if y < 2000 else 20
            for i in range(365):
                values.append((dt.date(y, 1, 1) + dt.timedelta(days=i), 35.0 if i < hot else 20.0))
        return {"values": values, "then_years": then_years, "now_years": now_years, "threshold": 30.0, "cmp": "ge",
                "relative": False, "variable": "temperature_2m_max", "metric": "hot_days", "avg_then": 10.0,
                "avg_now": 20.0, "direction": 1, "lat": 0, "lon": 0}

    def test_climate_recount_matches_and_catches_tampering(self):
        raw = self._climate_raw()
        self.assertEqual(_recount_climate(raw).status, "pass")
        raw["avg_now"] = 21.0
        with self.assertRaises(RecountMismatch):
            _recount_climate(raw)

    def test_weather_recount(self):
        start = dt.date(2024, 1, 1)
        rain = [(start + dt.timedelta(days=i), 5.0 if (start + dt.timedelta(days=i)).weekday() >= 5 else 0.0) for i in range(70)]
        raw = {"rain": rain, "group": "weekend", "country": "GB", "subdiv": None, "threshold": 1.0, "n_group": 20,
               "rate_group": 100.0, "rate_other": 0.0, "p": 0.0, "start": start, "end": start + dt.timedelta(days=69)}
        self.assertEqual(_recount_weather_days(raw).status, "pass")
        raw["rate_other"] = 5.0
        with self.assertRaises(RecountMismatch):
            _recount_weather_days(raw)


class AfterRain(unittest.TestCase):
    def _rows(self, cooler_after_rain: float):
        """Two months; it rains every third day; the day after rain is `cooler_after_rain` °C cooler.
        July is 5 °C cooler overall and rainier, so an unweighted comparison would be skewed by the season."""
        rows, d = [], dt.date(2020, 6, 1)
        while d < dt.date(2020, 8, 1):
            base = 35.0 if d.month == 6 else 30.0
            rained_yesterday = (d - dt.timedelta(days=1)).day % (3 if d.month == 6 else 2) == 0
            t = base - (cooler_after_rain if rained_yesterday else 0)
            rain = 10.0 if d.day % (3 if d.month == 6 else 2) == 0 else 0.0
            rows.append({"date": d, "precipitation_sum": rain, "temperature_2m_max": t, "apparent_temperature_max": t + 4})
            d += dt.timedelta(days=1)
        return rows

    def test_same_month_comparison_and_recount(self):
        from reelbot.recipes.after_rain import pairs, weighted_means
        from reelbot.verify import RecountMismatch, _recount_after_rain

        rows = self._rows(2.0)
        data = pairs(rows, [6, 7], 5.0, 1.0)
        t_rain, t_dry = weighted_means(data, 2)
        self.assertAlmostEqual(t_rain - t_dry, -2.0, places=9)  # the season doesn't leak into the gap
        f_rain, f_dry = weighted_means(data, 3)
        raw = {"rows": rows, "months": [6, 7], "rain_mm": 5.0, "dry_mm": 1.0, "t_rain": t_rain, "t_dry": t_dry,
               "f_rain": f_rain, "f_dry": f_dry, "n_rain": sum(p[1] for p in data), "n_dry": sum(1 - p[1] for p in data)}
        self.assertEqual(_recount_after_rain(raw).status, "pass")
        raw["t_rain"] += 0.1
        with self.assertRaises(RecountMismatch):
            _recount_after_rain(raw)

    def test_verdict_follows_the_thermometer(self):
        from reelbot.recipes.after_rain import _verdict

        self.assertEqual(_verdict(-1.2, 0.0004), ("MYTH", "HIGH"))
        self.assertEqual(_verdict(0.8, 0.004), ("TRUE", "MEDIUM"))
        self.assertEqual(_verdict(-0.1, 0.4), ("INCONCLUSIVE", "LOW"))


class SourcedClaims(unittest.TestCase):
    def test_safe_calculator(self):
        from reelbot.recipes.sourced_claim import safe_eval

        self.assertAlmostEqual(safe_eval("w / (h * 1000) * 3437.75", {"w": 6, "h": 400}), 0.0515662, places=6)
        self.assertEqual(safe_eval("max(a, b) - abs(-2)", {"a": 3, "b": 5}), 3)
        for bad in ("__import__('os')", "open('x')", "a.real", "[1, 2]"):
            with self.assertRaises(Exception):
                safe_eval(bad, {"a": 1})

    def test_citation_needs_the_quote_and_number_on_the_page(self):
        from reelbot.recipes import sourced_claim as sc

        url = "https://example.org/wall"
        sc._page_cache[url] = sc._normalise("Intro. It is 6 m (19 ft 8 in) across the bottom, narrowing up to 5 m across the top.[12] More.")
        fact = {"value": 6, "url": url, "quote": "and 6 m (19 ft 8 in) across the bottom, narrowing up to 5 m"}
        self.assertTrue(sc.verify_fact(fact)[0])
        self.assertFalse(sc.verify_fact({**fact, "value": 7})[0])  # number not in the quote
        sc._page_cache[url + "/t"] = sc._normalise("The tariff is equivalent to INR 4.80/kWh on the basis of a single daily cycle.")
        self.assertTrue(sc.verify_fact({"value": 4.8, "url": url + "/t", "quote": "equivalent to INR 4.80/kWh on the basis of"})[0])
        self.assertFalse(sc.verify_fact({**fact, "quote": "it is 6 m wide at every point along its length"})[0])  # not on the page

    def test_locked_lines_use_only_on_screen_numbers(self):
        from reelbot.recipes.sourced_claim import _caveat, _short, _stat_line

        self.assertEqual(_short("EYE'S LIMIT AT ISS", 12), "EYE'S LIMIT")  # whole words, never EYE'S LIMI
        self.assertEqual(_stat_line("It looks about 20 times narrower.", 19.4, "×"), "It looks 19.4 times narrower.")
        self.assertEqual(_stat_line("Over 3 days it is 50 times more.", 19.4, "×"), "That's a factor of 19.4.")
        self.assertEqual(_stat_line("It looks 19.4 times narrower.", 19.4, "×"), "It looks 19.4 times narrower.")
        self.assertEqual(_caveat("The wall is thousands of kilometres long."), "")  # unsourced extra facts
        self.assertEqual(_caveat("This is about the naked eye."), "This is about the naked eye.")

    def test_about_the_same_counts_agreeing_sources(self):
        from unittest import mock

        from reelbot.recipes import sourced_claim as sc

        facts = [{"id": f"{s}{i}", "label": f"{s} {i}", "value": v, "unit": "%", "url": f"https://pubmed.ncbi.nlm.nih.gov/{i}/",
                  "quote": "q"} for i, (m, w) in enumerate([(11.6, 11.8), (20.4, 17.9), (24.0, 25.0)]) for s, v in (("m", m), ("w", w))]
        research = {"facts": facts,
                    "calculations": [{"id": "men", "label": "Men", "formula": "(m0 + m1 + m2) / 3", "unit": "%"},
                                     {"id": "women", "label": "Women", "formula": "(w0 + w1 + w2) / 3", "unit": "%"}],
                    "test": {"left": "women", "op": "~", "right": "men", "tolerance": 0.15, "if_true": "MYTH", "explain": ""},
                    "chart": {"items": []}, "location": None}
        with mock.patch.object(sc, "verify_fact", return_value=(True, "verified")):
            r = sc.sourced_claim({"claim": "Women respond differently", "research": research, "research_retried": True})
        self.assertEqual((r.verdict, r.confidence), ("MYTH", "HIGH"))  # three studies agree: about the same
        self.assertIn("≈", r.facts["Test"])

    def test_allowed_sources_drop_blog_copies(self):
        from reelbot.recipes import sourced_claim as sc

        url = "https://fitchef.com/blog/muscle"
        sc._page_cache[url] = sc._normalise("Men gained 20.4% in muscle size after twelve weeks of training.")
        fact = {"id": "m", "label": "Men muscle gain", "value": 20.4, "url": url, "quote": "Men gained 20.4% in muscle size after twelve"}
        self.assertEqual(len(sc._verified({"facts": [fact]})[0]), 1)  # no list: any site
        facts, checks = sc._verified({"facts": [fact]}, ["pubmed.ncbi.nlm.nih.gov", "nih.gov"])
        self.assertEqual(facts, {})
        self.assertIn("not an allowed source", checks[0]["why"])
        self.assertTrue(sc._allowed_source("https://pmc.ncbi.nlm.nih.gov/articles/PMC1", ["nih.gov"]))

    def test_recount_catches_a_changed_result(self):
        from reelbot.verify import RecountMismatch, _recount_sourced

        raw = {"research": {"facts": [{"id": "w", "value": 6}, {"id": "h", "value": 400}],
                            "calculations": [{"id": "r", "formula": "h * 1000 / w"}]},
               "checks": [{"id": "w", "ok": True}, {"id": "h", "ok": True}], "values": {"r": 400 * 1000 / 6}}
        self.assertEqual(_recount_sourced(raw).status, "pass")
        raw["values"]["r"] = 1.0
        with self.assertRaises(RecountMismatch):
            _recount_sourced(raw)


class Explained(unittest.TestCase):
    def test_quotes_must_be_on_the_page_and_clips_stay_verbatim(self):
        from reelbot.recipes import sourced_claim as sc
        from reelbot.recipes.tradeoff import _clip

        url = "https://example.org/project"
        sc._page_cache[url] = sc._normalise("The project will support grid stability as the share of solar energy rises.")
        self.assertTrue(sc.verify_quote(url, "will support grid stability as the share of solar energy rises")[0])
        self.assertFalse(sc.verify_quote(url, "will destroy the forest corridor for ever and the share of solar")[0])
        long = "word " * 60
        self.assertTrue(_clip(long).endswith("…") and long.startswith(_clip(long).strip("…")))
        self.assertEqual(_clip("depended on coal at night"), "…depended on coal at night")  # an excerpt says so
        self.assertEqual(_clip("Sahyadris must be protected."), "Sahyadris must be protected.")

    def test_revision_keeps_scenes_the_fresh_data_adds(self):
        from reelbot.make import _carry_wording

        fresh = [{"type": t, "narration": "new", "headline": "new"} for t in ("hook", "map", "ledger", "bars", "verdict")]
        previous = [{"type": t, "narration": "old", "headline": "old"} for t in ("hook", "map", "ledger", "verdict")]
        out = _carry_wording(fresh, previous)
        self.assertEqual([s["type"] for s in out], ["hook", "map", "ledger", "bars", "verdict"])
        self.assertEqual(out[2]["narration"], "old")  # wording kept where the scene existed
        self.assertEqual(out[3]["narration"], "new")

    def test_trade_off_has_no_confidence_line(self):
        from reelbot.caption import verdict_line

        self.assertEqual(verdict_line("TRADE-OFF", ""), "⚖️ TRADE-OFF · no single right answer")
        self.assertEqual(verdict_line("MYTH", "HIGH"), "❌ MYTH · high confidence")

    def test_topics_wait_for_their_start_date(self):
        from reelbot.make import pick_topic

        state = {"topics": {"later": {"id": "later", "status": "queued", "not_before": "2999-01-01"},
                            "now": {"id": "now", "status": "queued"}}}
        self.assertEqual(pick_topic(state, None)["id"], "now")
        self.assertEqual(pick_topic(state, "later")["id"], "later")  # asking for it by name still works
        state["topics"]["urgent"] = {"id": "urgent", "status": "queued", "priority": 1}
        self.assertEqual(pick_topic(state, None)["id"], "urgent")  # priority jumps the queue


class Director(unittest.TestCase):
    def test_code_check_blocks_imports_typed_numbers_and_network(self):
        from reelbot.director import check_code

        good = 'import React from "react";\nimport { interpolate } from "remotion";\n' \
               'export const Scene = ({ data }) => frame > 30 && <div>{d.headline}</div>;'
        self.assertEqual(check_code(good), [])
        self.assertTrue(check_code(good.replace("{d.headline}", "45 days")))  # a number typed into the text
        self.assertTrue(check_code(good + '\nimport x from "lodash";'))
        self.assertTrue(check_code(good + "\nfetch('https://x');"))
        self.assertTrue(check_code(good.replace("export const Scene", "export const Other")))

    def test_committed_registry_is_the_empty_one(self):
        from reelbot import config, director

        self.assertEqual((config.VIDEO_DIR / "src" / "custom" / "index.ts").read_text(encoding="utf-8"), director.EMPTY_REGISTRY)

    def test_custom_scenes_unwrap_to_their_template(self):
        from reelbot.director import _key, _swap, library_scenes

        scenes = [{"type": "hook", "narration": "a"}, {"type": "bars", "narration": "b", "bars": [], "audio": "x.wav", "durationInFrames": 90}]
        swapped = _swap(scenes, [{"scene": 1, "name": "c_h1_1"}])
        self.assertEqual(swapped[1]["type"], "custom")
        self.assertEqual(swapped[1]["durationInFrames"], 90)
        self.assertEqual(library_scenes(swapped)[1]["type"], "bars")
        self.assertEqual(_key(scenes + [{"type": "bars"}], 2), "bars#1")


class Names(unittest.TestCase):
    def test_new_names_are_learned_once_and_bad_phonemes_dropped(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        from reelbot import tts
        from reelbot.store import LocalStore

        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp))
            reply = {"words": {"Lonavala": "lˈoʊnəvˌɑlə", "Khandala": "kʰ@ndala", "Pune": "pˈunɛ", "Missing": "mˈɪsɪŋ",
                               "Parallel": "pˈɛɹəlɛl", "Rs": "ɹˈupiːz", "NCP-SP": "ˈɛn"}}
            saved = dict(tts.PRONUNCIATIONS)
            try:
                with mock.patch("reelbot.store.get_store", return_value=store),                      mock.patch("reelbot.llm.complete_json", return_value=reply):
                    notes = tts.learn_names(["From Lonavala to Khandala and Pune. Parallel charges Rs 5. NCP-SP said."])
                for word in ("Parallel", "Rs", "NCP-SP"):  # English words, units and abbreviations are not names
                    self.assertNotIn(word, store.get_json(tts.LEARNED_KEY))
                self.assertIn("Lonavala", tts.PRONUNCIATIONS)
                self.assertNotIn("Khandala", tts.PRONUNCIATIONS)  # "@" isn't a phoneme the voice knows
                self.assertNotIn("Missing", tts.PRONUNCIATIONS)  # not in the lines
                self.assertEqual(set(store.get_json(tts.LEARNED_KEY)), {"Lonavala", "Pune"})
                self.assertTrue(notes and "Lonavala" in notes[0])
                self.assertIn("lˈoʊnəvˌɑlə", tts.to_phonemes("We drove to Lonavala."))
            finally:
                tts.PRONUNCIATIONS.clear()
                tts.PRONUNCIATIONS.update(saved)


class Story(unittest.TestCase):
    def _research(self):
        url = "https://example.org/nino"
        return url, {"facts": [{"id": "peak", "label": "Peak", "value": 2.4, "unit": "C", "url": url, "quote": "peak"}],
                     "beats": [{"chapter": "Q", "tag": "NOW", "headline": "A *question*?", "narration": "Has it happened?", "open": True, "world": {"warm": 0}},
                               {"chapter": "P", "tag": "1982", "headline": "A *record*", "narration": "It hit 2.4 degrees.", "refs": ["peak"], "url": url,
                                "quote": "q", "stat": {"ref": "peak", "label": "x", "decimals": 1}},
                               {"chapter": "P", "tag": "1997", "headline": "Worse", "narration": "It hit 9.9 degrees.", "refs": ["peak"], "url": url, "quote": "q"},
                               {"chapter": "P", "tag": "2000", "headline": "A blog", "narration": "No numbers.", "url": "https://blog.example.net/x", "quote": "q"}]}

    def test_only_checked_beats_survive(self):
        from unittest import mock

        from reelbot.recipes import story

        url, research = self._research()
        with mock.patch.object(story, "verify_quote", return_value=(True, "verified")), \
             mock.patch("reelbot.recipes.sourced_claim.verify_fact", return_value=(True, "verified")):
            *_, beats, checks = story._check(research, ["example.org"])
        self.assertEqual([b["tag"] for b in beats], ["NOW", "1982"])  # a number with no source, and a blog, are dropped
        self.assertEqual({c["why"] for c in checks if not c["ok"]},
                         {"uses a number that isn't one of its verified facts", "not an allowed source for this topic"})

    def test_ideas_and_caption_stay_in_the_niche(self):
        from reelbot.caption import _tags
        from reelbot.ideas import NICHE_RECIPES

        self.assertEqual(NICHE_RECIPES, ("story",))  # no city weather, no politics
        self.assertEqual(_tags(["#elnino", "#science", "#a", "#b", "#c"]), ["#elnino", "#a", "#b", "#science", "#mythbusting"])


class ImageBudget(unittest.TestCase):
    def test_phoenix_falls_back_to_flux_then_stops_under_the_cap(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        from reelbot import visuals
        from reelbot.store import LocalStore

        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp))
            sent = []

            class Reply:
                text = '{"image": ""}'

                def raise_for_status(self):
                    pass

                def json(self):
                    return {"image": ""}

            def post(url, headers, json, timeout):
                sent.append(json["model"])
                return Reply()

            with mock.patch("reelbot.store.get_store", return_value=store), mock.patch.object(visuals.requests, "post", post),                  mock.patch.object(visuals.config, "env", lambda k, d=None: "secret" if k == "TELEGRAM_WEBHOOK_SECRET" else d):
                for _ in range(12):
                    visuals.illustrate("x", Path(tmp) / "a.jpg", "phoenix")
            self.assertEqual(sent[:2], ["phoenix", "phoenix"])  # 6,400 of 8,000
            self.assertEqual(set(sent[2:]), {"flux"})
            self.assertLessEqual(store.get_json(visuals.BUDGET_KEY)["used"], visuals.DAILY_NEURONS)
            self.assertIn("used up", visuals.last_skip)


class OneReelADay(unittest.TestCase):
    def test_daily_run_skips_only_for_todays_or_fresh_drafts(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        from reelbot.make import draft_waiting
        from reelbot.store import LocalStore, draft_key

        now = dt.datetime(2026, 10, 31, 1, 30, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp, mock.patch("reelbot.make.get_store") as gs:
            store = LocalStore(Path(tmp))
            gs.return_value = store

            def drafts(**made):  # draft id -> (status, hours before now)
                store.put_json("state.json", {"drafts": {d: s for d, (s, _) in made.items()}})
                for d, (_, hours) in made.items():
                    store.put_json(draft_key(d), {"created": (now - dt.timedelta(hours=hours)).isoformat()})

            drafts(h1=("published", 30), h2=("pending_review", 42))  # old posted reel, stale review
            self.assertIsNone(draft_waiting(now))
            drafts(h1=("published", 1))  # a late backup run after today's reel
            self.assertEqual(draft_waiting(now), "h1")
            drafts(h1=("pending_review", 10))  # yesterday's draft still fresh
            self.assertEqual(draft_waiting(now), "h1")
            drafts(h1=("approved", 60))  # approved, waiting for its slot
            self.assertEqual(draft_waiting(now), "h1")


class SharedState(unittest.TestCase):
    def test_saving_a_draft_keeps_changes_made_meanwhile(self):
        import tempfile
        from pathlib import Path

        from reelbot.make import update_state
        from reelbot.store import LocalStore

        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp))
            store.put_json("state.json", {"drafts": {"h001": "pending_review"}, "counter": 1})
            stale = store.get_json("state.json")  # a render starts with this copy...
            fresh = store.get_json("state.json")
            fresh["drafts"]["h001"] = "dropped"  # ...you tap Drop while it renders...
            store.put_json("state.json", fresh)
            stale["drafts"]["h002"] = "pending_review"  # ...and the render finishes
            update_state(store, lambda s: s["drafts"].update(h002="pending_review"))
            self.assertEqual(store.get_json("state.json")["drafts"], {"h001": "dropped", "h002": "pending_review"})


class StoryDirection(unittest.TestCase):
    def test_the_first_beat_says_what_is_being_tested(self):
        from reelbot.recipes.story import myth_first
        scene = myth_first({"chapter": "THE QUESTION", "headline": "Black holes: *vacuum cleaners*?"})
        self.assertEqual(scene["chapter"], "THE MYTH")
        self.assertEqual(scene["headline"], "The myth: Black holes: *vacuum cleaners*")
        self.assertEqual(myth_first({"headline": "The myth: *Earth heals*"})["headline"], "The myth: *Earth heals*")

    def test_callouts_never_cover_a_number_or_stamp_and_stay_few(self):
        from reelbot.recipes.story import MAX_CALLOUTS, _tidy_world
        label = {"callout": {"label": "x"}}
        scenes = [{"tag": "TODAY", "world": dict(label), **extra} for extra in ({"stat": {"value": 1}}, {"stamp": "MYTH"}, *[{}] * 6)]
        _tidy_world(scenes)
        self.assertNotIn("callout", scenes[0]["world"])
        self.assertNotIn("callout", scenes[1]["world"])
        shot = [{"tag": "x", "world": {"callout": {"label": "y"}}, "shot": {"kind": "cards"}}]
        _tidy_world(shot)
        self.assertNotIn("callout", shot[0]["world"])  # it would ghost through behind the shot
        self.assertEqual(sum("callout" in s["world"] for s in scenes), MAX_CALLOUTS)
        self.assertEqual({s["tag"] for s in scenes}, {""})  # a tag that never changes says nothing

    def test_science_claims_become_stories_but_others_keep_their_recipe(self):
        from reelbot.make import daily_recipe
        self.assertEqual(daily_recipe({"recipe": "sourced_claim", "params": {"claim": "x"}}), "story")
        self.assertEqual(daily_recipe({"recipe": "sourced_claim", "params": {"research": {"facts": []}}}), "sourced_claim")
        for keep in ("explainer", "tradeoff", "weather_days", "story"):
            self.assertEqual(daily_recipe({"recipe": keep, "params": {}}), keep)

    def test_a_reel_can_choose_any_world(self):
        from pathlib import Path
        from reelbot.recipes.story import RESEARCH_PROMPT, WORLDS
        index = (Path(__file__).parents[2] / "video/src/worlds/index.ts").read_text(encoding="utf-8")
        for world in WORLDS:
            self.assertIn(world, index)
            self.assertIn(f'"{world}"', RESEARCH_PROMPT)


class Reach(unittest.TestCase):
    def test_every_reel_ends_by_asking_people_to_pass_it_on(self):
        from reelbot.recipes.story import SHARE_MYTH, share_last
        out = share_last([{"type": "hook"}, {"type": "cta", "headline": "What next?", "narration": "Drop a claim in the comments."}], SHARE_MYTH)
        self.assertEqual(out[-1]["narration"], SHARE_MYTH + " Or comment below.")
        self.assertEqual(out[-1]["headline"], "Send this to a friend *who still believes it*")

    def test_a_written_ending_survives_if_it_still_asks(self):
        from reelbot.recipes.story import SHARE_MYTH, share_last
        said = "Black holes are just heavy. " + SHARE_MYTH
        self.assertEqual(share_last([{"type": "beat", "headline": "x", "narration": said}], SHARE_MYTH)[-1]["narration"], said)

    def test_the_ask_fits_the_answer(self):
        from reelbot.recipes import RecipeResult
        from reelbot.recipes.story import SHARE_MYTH, SHARE_OTHER, SHARE_TRUE, share_line

        def result(**kw):
            r = RecipeResult.__new__(RecipeResult)
            r.world, r.share, r.verdict = kw.get("world"), kw.get("share", ""), kw.get("verdict", "")
            return r
        self.assertEqual(share_line(result(verdict="MYTH")), SHARE_MYTH)
        self.assertEqual(share_line(result(verdict="TRUE")), SHARE_TRUE)
        self.assertEqual(share_line(result(verdict="TRADE-OFF")), SHARE_OTHER)
        self.assertEqual(share_line(result(world="Cosmos", share="Send this to a friend who loves space.")), "Send this to a friend who loves space.")

    def test_a_closing_line_never_carries_an_unchecked_number(self):
        from reelbot.recipes.story import _pass_on, _share
        self.assertEqual(_pass_on({"pass_on": "It is 5 times heavier."}, "Just heavy."), "Just heavy.")
        self.assertEqual(_pass_on({"pass_on": "Black holes don't suck."}, "x"), "Black holes don't suck.")
        self.assertEqual(_share({"share": "Tell your friends!"}), "")

    def test_captions_open_with_the_subject(self):
        from reelbot.writer import KEYWORD_FIRST
        self.assertTrue(KEYWORD_FIRST.match("Black hole myth: do they really suck everything in?"))
        self.assertFalse(KEYWORD_FIRST.match("Do black holes suck everything in? Let's check: maybe not"))
        self.assertFalse(KEYWORD_FIRST.match("Ever wondered about this?"))


class Shots(unittest.TestCase):
    V = {"light": 300000.0, "sound": 0.343, "cells": 30.0, "germs": 38.0}

    def test_shot_numbers_come_only_from_verified_facts(self):
        from reelbot.recipes.story import _shot
        race = {"kind": "compare", "mode": "race", "items": [{"label": "Light", "ref": "light", "suffix": "km/s", "icon": "lightning"},
                                                              {"label": "Sound", "ref": "sound", "suffix": " km/s", "icon": "sound"}]}
        shot = _shot(race, self.V, set())
        self.assertEqual([i["text"] for i in shot["items"]], ["300,000 km/s", "0.343 km/s"])
        race["items"][1]["ref"] = "not_a_fact"
        self.assertIsNone(_shot(race, self.V, set()))

    def test_words_in_a_shot_cannot_sneak_in_numbers(self):
        from reelbot.recipes.story import _shot
        line = {"kind": "timeline", "points": [{"year": "1982", "label": "First"}, {"year": "1997", "label": "Second"}]}
        self.assertIsNone(_shot(line, self.V, {"1982"}))
        self.assertIsNotNone(_shot(line, self.V, {"1982", "1997"}))

    def test_counts_become_dots_that_fit(self):
        from reelbot.recipes.story import MAX_DOTS, _shot
        shot = _shot({"kind": "count", "groups": [{"label": "Cells", "ref": "cells", "suffix": " trillion"},
                                                  {"label": "Germs", "ref": "germs", "suffix": " trillion"}], "unit": "trillion"}, self.V, set())
        self.assertEqual([g["n"] for g in shot["groups"]], [30, 38])
        big = _shot({"kind": "count", "groups": [{"label": "a", "ref": "light"}, {"label": "b", "ref": "sound"}]}, self.V, set())
        self.assertTrue(all(1 <= g["n"] <= MAX_DOTS for g in big["groups"]))

    def test_unknown_shots_and_icons_are_safe(self):
        from reelbot.recipes.story import _shot, _txt
        self.assertIsNone(_shot({"kind": "hologram"}, self.V, set()))
        self.assertIsNone(_shot("cards", self.V, set()))
        cards = _shot({"kind": "cards", "items": [{"icon": "unicorn", "label": "x"}]}, self.V, set())
        self.assertEqual(cards["items"][0]["icon"], "spark")
        self.assertEqual(_txt("cell scientist, Karolinska Institutet, Sweden", 44), "cell scientist, Karolinska Institutet")

    def test_every_shot_kind_and_icon_is_drawn(self):
        from pathlib import Path
        from reelbot.recipes.story import SHOT_ICONS
        tsx = (Path(__file__).parents[2] / "video/src/story/Shots.tsx").read_text(encoding="utf-8")
        rich = (Path(__file__).parents[2] / "video/src/scenes/rich.tsx").read_text(encoding="utf-8")
        for kind in ("cards", "person", "compare", "count", "timeline", "steps", "layers", "tilt"):
            self.assertIn(f'case "{kind}"', tsx)
        for icon in SHOT_ICONS:
            self.assertTrue(f"{icon}:" in tsx or f'case "{icon}"' in rich, icon)


class Planets(unittest.TestCase):
    def test_a_cut_away_shows_the_real_planet(self):
        from reelbot.recipes.story import _shot
        shot = _shot({"kind": "layers", "body": "Jupiter", "name": "Jupiter", "items": [{"label": "Cloud tops"}, {"label": "Fuzzy core"}]}, {}, set())
        self.assertEqual(shot["body"], "jupiter")
        odd = _shot({"kind": "layers", "body": "pluto", "items": [{"label": "a"}, {"label": "b"}]}, {}, set())
        self.assertNotIn("body", odd)  # drawn as a plain sphere, never a wrong planet

    def test_every_planet_the_research_can_name_is_drawn(self):
        from pathlib import Path
        from reelbot.recipes.story import PLANETS
        tsx = (Path(__file__).parents[2] / "video/src/worlds/planets.tsx").read_text(encoding="utf-8")
        for planet in PLANETS:
            self.assertIn(f'"{planet}"', tsx)


class WholeLists(unittest.TestCase):
    def test_the_five_senses_are_five_cards(self):
        from reelbot.recipes.story import _shot
        senses = [{"icon": i, "tag": t, "label": t} for i, t in
                  (("eye", "Sight"), ("ear", "Hearing"), ("hand", "Touch"), ("tongue", "Taste"), ("nose", "Smell"))]
        self.assertEqual(len(_shot({"kind": "cards", "items": senses}, {}, set())["items"]), 5)


class Sets(unittest.TestCase):
    GOOD = """import React from "react";
import { random } from "remotion";
import type { WorldProps } from "../worlds";
import { beatCam, type Cam, makeIso, Stage } from "./kit";
const CAMS: Cam[] = [
  { x: 1, y: 1, zoom: 40 },
  { x: 2, y: 1, zoom: 50 },
];
export const Set: React.FC<WorldProps> = ({ index, into }) => {
  const iso = makeIso(beatCam(CAMS, index, into));
  return <Stage>{iso.label({ x: 1, y: 1, text: "Inner ear", sub: "Balance" })}</Stage>;
};
"""

    def test_a_good_set_passes(self):
        from reelbot.sets import check_code
        self.assertEqual(check_code(self.GOOD, 2), [])

    def test_a_set_never_puts_numbers_on_screen(self):
        from reelbot.sets import check_code
        bad = self.GOOD.replace('text: "Inner ear"', 'text: "5 senses"')
        self.assertTrue(any("number" in p for p in check_code(bad, 2)))

    def test_code_between_tags_is_not_text(self):
        from reelbot.sets import check_code
        code = self.GOOD.replace("return <Stage>", "const add = (x: number, y: number, el: unknown) => el;\n  add(3.9, 2.1, (\n    <g />\n  ), 3);\n  return <Stage>")
        self.assertEqual(check_code(code, 2), [])
        self.assertTrue(check_code(self.GOOD.replace("</Stage>", "<text>12 senses</text></Stage>"), 2))

    def test_one_camera_per_beat_and_safe_imports(self):
        from reelbot.sets import check_code
        self.assertEqual(check_code(self.GOOD, 3), [])  # a camera count that doesn't match is harmless, never a rejection
        self.assertTrue(any("CAMS" in p for p in check_code(self.GOOD.replace("const CAMS", "const VIEWS"), 2)))
        sneaky = self.GOOD.replace('import { random } from "remotion";', 'import { random } from "remotion";\nimport fs from "fs";')
        self.assertTrue(any("imports" in p for p in check_code(sneaky, 2)))
        self.assertTrue(any("Math.random" in p for p in check_code(self.GOOD + "const jitter = Math.random();\n", 2)))

    def test_with_a_set_only_real_photos_cut_away(self):
        from reelbot.sets import fewer_shots
        kinds = ["steps", "photo", "cards", "count", "photo", "compare", "photo", "photo"]
        scenes = [{"shot": {"kind": k}} for k in kinds] + [{"headline": "no shot"}]
        kept = [s["shot"]["kind"] for s in fewer_shots(scenes) if s.get("shot")]
        self.assertEqual(kept, ["photo"] * 3)  # flat cards go; the set shows them, moving


class Photos(unittest.TestCase):
    def test_only_open_licences_and_clean_marks(self):
        from reelbot.photos import OPEN_LICENSE, _marks
        for ok in ("Public domain", "CC0", "CC BY 4.0", "CC BY 2.0", "PD-USGov-NASA"):
            self.assertTrue(OPEN_LICENSE.match(ok), ok)
        self.assertIsNone(OPEN_LICENSE.match("GFDL"))
        marks = _marks([{"type": "circle", "points": [[1.4, 0.5]], "r": 0.5, "label": "Vein 3"},
                        {"type": "arrow", "points": [[0.1, 0.1]]}, {"type": "blob", "points": [[0, 0]]},
                        {"type": "path", "points": [[0, 0], [0.5, 0.5], [1, 1]], "label": "Route"}])
        self.assertEqual([m["type"] for m in marks], ["circle", "path"])  # an arrow needs two points
        self.assertEqual(marks[0]["points"], [[1.0, 0.5]])
        self.assertEqual(marks[0]["r"], 0.25)
        self.assertEqual(marks[0]["label"], "Vein")  # no digits on screen

    def test_sets_are_off_unless_switched_on(self):
        import os
        from reelbot.sets import enabled
        os.environ.pop("SETS", None)
        self.assertFalse(enabled({"params": {}}))
        self.assertTrue(enabled({"params": {"set": True}}))


class CoverLine(unittest.TestCase):
    def test_the_cover_says_the_myth_as_a_sentence(self):
        from reelbot.recipes.story import cover_line
        scene = {"headline": "The myth: *closer* means summer", "narration": "The myth: summer is hot because Earth moves closer to the Sun. Is it?"}
        self.assertEqual(cover_line(scene), "The myth: summer is hot because Earth moves *closer* to the Sun.")

    def test_without_the_word_myth_it_uses_the_first_sentence(self):
        from reelbot.recipes.story import cover_line
        self.assertEqual(cover_line({"headline": "x", "narration": "water spins the other way down south. Let's check"}),
                         "The myth: water spins the other way down south.")


class SetBeatMatch(unittest.TestCase):
    def test_the_plan_is_read_from_the_set(self):
        from reelbot.sets import plan_lines
        code = 'const PLAN: string[] = [\n  "beat 0: the whole bathroom",\n  "beat 1: the planet with storms",\n];\nconst CAMS = [];'
        self.assertEqual(plan_lines(code), ["beat 0: the whole bathroom", "beat 1: the planet with storms"])
        self.assertEqual(plan_lines("const CAMS = [];"), [])

    def test_one_beat_with_the_wrong_picture_fails_the_set(self):
        from reelbot.sets import mismatched
        scenes = [{"narration": "a"}, {"narration": "b", "shot": {"kind": "cards"}}, {"narration": "c"}]
        verdict = {"pass": True, "beats": [{"beat": 0, "matches": True}, {"beat": 1, "matches": False},
                                           {"beat": 2, "matches": False, "shows": "South America", "fix": "show the sink"}]}
        wrong = mismatched(verdict, scenes)
        self.assertEqual(len(wrong), 1)  # beat 1 has a card on top, so only beat 2 counts
        self.assertIn("South America", wrong[0])
        self.assertIn("show the sink", wrong[0])


class Ambience(unittest.TestCase):
    def test_the_background_fits_the_topic(self):
        from reelbot.make import ambience
        storm = [{"narration": "Lightning strikes during storms."}, {"narration": "Thunder follows the flash."}]
        sea = [{"narration": "Ocean waves carry heat."}, {"headline": "The *sea* rises"}]
        plain = [{"narration": "Black holes are just heavy."}]
        self.assertEqual(ambience(storm), "amb-storm")
        self.assertEqual(ambience(sea), "amb-ocean")
        self.assertIsNone(ambience(plain))
        museum = 'const PLAN: string[] = ["beat 0: the museum gallery", "beat 1: a gallery display"];'
        self.assertEqual(ambience(plain, museum), "amb-room")


class NewsStyle(unittest.TestCase):
    def test_news_never_says_myth_but_myths_still_do(self):
        from reelbot.caption import NEWS_TAGS, _tags
        from reelbot.recipes.story import _prompt, myth_first
        news = _prompt("news").format(claim="Why did rates rise?", brief="")
        self.assertIn("THE NEWS", news)
        self.assertIn("Return JSON only", news)
        self.assertNotIn("WHY THE MYTH FAILS", news)
        self.assertNotIn("{photos}", news)
        self.assertIn("WHY THE MYTH FAILS", _prompt())
        scene = {"chapter": "X", "headline": "Loans got *costlier*"}
        self.assertEqual(myth_first(scene, "news"), {"chapter": "THE NEWS", "headline": "Loans got *costlier*"})
        self.assertTrue(myth_first(scene)["headline"].startswith("The myth:"))
        self.assertEqual(_tags(["#japan"], NEWS_TAGS), ["#japan", "#worldnews", "#explained"])


class NumberFormat(unittest.TestCase):
    def test_a_rate_is_not_rounded_away(self):
        from reelbot.recipes.sourced_claim import _fmt
        self.assertEqual([_fmt(v) for v in (2.75, 1.5, 4.0, 3.14159, 37.26, 1200)], ["2.75", "1.5", "4.0", "3.1", "37.3", "1,200"])


class CompanyStyle(unittest.TestCase):
    def test_company_reels_explain_and_never_advise(self):
        from reelbot.caption import NOT_ADVICE, build_caption
        from reelbot.recipes import RecipeResult
        from reelbot.recipes.story import _prompt, myth_first
        from reelbot.writer import Package
        p = _prompt("company").format(claim="What does Integris Medtech do?", brief="")
        self.assertIn("NEW IPO", p)
        self.assertIn("Never say or hint whether to buy", p)
        self.assertNotIn("WHY THE MYTH FAILS", p)
        self.assertEqual(myth_first({"headline": "Tiny *stents*"}, "company")["chapter"], "NEW IPO")
        self.assertIn("selling its shares to the public for the first time", p)
        r = RecipeResult(scenes=[], facts={}, sources=[], verdict="EXPLAINED", confidence="", summary="x", raw={"style": "company"})
        cap = build_caption(r, Package(opening="Integris Medtech explained: who makes your heart stents?", hashtags=["#healthcare"]), "EXPLAINED #046")
        self.assertIn(NOT_ADVICE, cap)
        self.assertTrue(cap.rstrip().endswith("#healthcare #ipo #nse"))
        self.assertNotIn("mythbusting", cap)


class SetCheck(unittest.TestCase):
    def test_a_missing_detail_does_not_fail_the_set(self):
        from reelbot.sets import mismatched
        scenes = [{"headline": "a"}, {"headline": "b"}, {"headline": "c", "shot": {"kind": "steps"}}]
        verdict = {"beats": [{"beat": 0, "matches": "partly", "shows": "map without one pin"},
                             {"beat": 1, "matches": False, "shows": "a brain"}, {"beat": 2, "matches": False}]}
        self.assertEqual(len(mismatched(verdict, scenes)), 1)


class SetKept(unittest.TestCase):
    def test_a_set_wrong_in_one_beat_is_kept(self):
        from reelbot.sets import kept_with_one_weak_beat as keep
        one = {"beats": [{"beat": 0, "matches": True}, {"beat": 3, "matches": False}]}
        self.assertEqual(keep(one, ["beat 3: shows a harbour, but ..."]), [3])
        self.assertIsNone(keep(one, ["beat 3: ...", "looks cheap: plain cubes"]))
        two = {"beats": [{"beat": 1, "matches": False}, {"beat": 3, "matches": False}]}
        self.assertIsNone(keep(two, ["beat 1: ...", "beat 3: ..."]))
        self.assertIsNone(keep({"beats": []}, ["broken drawing"]))


class DailyNews(unittest.TestCase):
    def test_only_fresh_new_events_with_sources_that_open(self):
        import datetime as dt
        from reelbot.news import usable
        def event(i, date="2026-12-18", urls=("https://a.com/1", "https://b.org/2")):
            return {"id": i, "event_date": date, "question": f"Why {i}?", "brief": "It happened.", "sources": list(urls)}
        events = [event("good"), event("old", "2026-12-10"), event("done"), event("one-site", urls=("https://a.com/1", "https://www.a.com/2")),
                  event("blocked", urls=("https://a.com/1", "https://blocked.com/2")), event("no-date", "soon"), "junk"]
        topics, notes = usable(events, {"news-done": {}}, dt.date(2026, 12, 19), loads=lambda u: "blocked" not in u)
        self.assertEqual([t["id"] for t in topics], ["news-good"])
        self.assertEqual(topics[0]["params"]["style"], "news")
        self.assertEqual(len(notes), 5)

    def test_queued_topics_first_then_news_searched_once(self):
        from unittest import mock
        from reelbot import make
        a, b = ({"id": i, "claim": i, "recipe": "story", "status": "queued", "params": {}} for i in ("news-a", "news-b"))
        with mock.patch.object(make.config, "DAILY_THEME", "news"), mock.patch.object(make.news, "find", return_value=[a, b]) as find:
            state = {"topics": {"mine": {"id": "mine", "status": "queued"}}}
            self.assertEqual(make.next_topic(state, None, None)[0]["id"], "mine")
            find.assert_not_called()
            state["topics"]["mine"]["status"] = "drafted"
            topic, rest = make.next_topic(state, None, None)
            self.assertEqual((topic["id"], len(rest)), ("news-a", 1))
            topic["status"] = "failed"
            topic, rest = make.next_topic(state, None, rest)
            topic["status"] = "failed"
            self.assertEqual(topic["id"], "news-b")
            with self.assertRaises(SystemExit):
                make.next_topic(state, None, rest)
            find.assert_called_once()


if __name__ == "__main__":
    unittest.main()
