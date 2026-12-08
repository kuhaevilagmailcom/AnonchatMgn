import unittest
import asyncio
import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from anonchat.db import Database
from anonchat.music_game import guess, vote_next, lock, public_state, result_text, ANSWER_RULES

from anonchat.music_game import matches, normalize, transliterate, suggest_tracks, _suggestion_index
from unittest.mock import patch
from anonchat.music_categories import category_pool, enrich_track, category_title, valid_year, priority_order
from anonchat.yandex_catalog import release_year


class MusicAnswers(unittest.TestCase):
    def test_compact_result_and_rules(self):
        track = {"artist": "Voskresenskii", "title": "Франсе",
                 "source_url": "https://music.yandex.ru/album/43499765/track/154687835",
                 "credit": "Voskresenskii", "license": "internal operator note"}
        text = result_text(track, "loss", 0, 1, 0)
        self.assertIn("<b>Voskresenskii — Франсе</b>", text)
        self.assertIn("Счёт: <b>0:1</b>", text)
        self.assertIn(">Яндекс Музыка</a>", text)
        self.assertNotIn("internal operator note", text)
        self.assertIn("Mini App", ANSWER_RULES)
        self.assertLess(len(ANSWER_RULES), 350)

    def test_categories_use_playlists_and_release_years(self):
        tracks = [
            {"artist": "A", "title": "Old", "categories": [], "release_year": 2011},
            {"artist": "B", "title": "Radio", "categories": ["radio_2013_2018"], "release_year": None},
            {"artist": "C", "title": "TikTok", "categories": ["tiktok_1", "rap"], "release_year": 2021},
            {"artist": "D", "title": "Charts", "categories": ["charts_2023_2024"], "release_year": None},
            {"artist": "E", "title": "New", "categories": [], "release_year": 2026},
            {"artist": "F", "title": "Unknown", "categories": ["rap"], "release_year": None},
        ]
        for category, indices in {"all": range(6), "retro": [0], "2013_2018": [1],
                                  "2019_2022": [2], "2023_2024": [3], "2025_2026": [4],
                                  "tiktok": [2], "rap": [2, 5], "hits": [1, 2, 3],
                                  "invalid": []}.items():
            self.assertEqual(category_pool(tracks, category), [tracks[i] for i in indices], category)
        enriched = enrich_track({"artist": "C", "title": "TikTok"}, {("c", "tiktok"): {"rap"}}, {("c", "tiktok"): 2021})
        self.assertEqual(enriched["release_year"], 2021)
        self.assertEqual(enriched["categories"], ["rap"])
        self.assertEqual(category_title({"game_category": "tiktok"}), "TikTok хиты")
        self.assertIsNone(valid_year(True))
        self.assertIsNone(valid_year("unknown"))
        self.assertEqual(release_year(SimpleNamespace(albums=[
            SimpleNamespace(year=2025), SimpleNamespace(year=None, release_date="2017-01-02")
        ])), 2017)

    def test_sparse_category_priority(self):
        tracks = [{"artist": "X", "title": str(i), "categories": ["rap"]} for i in range(20)]
        rare = {"artist": "Y", "title": "New", "categories": ["live_chart"], "release_year": 2026}
        ordered = priority_order(tracks + [rare], tracks[:10])
        self.assertIn(rare, ordered[:3])
        self.assertEqual(len(ordered), 21)
        self.assertEqual(len({t["title"] for t in ordered}), 21)
        from anonchat.music_game import category_keyboard
        keyboard = category_keyboard(tracks)
        self.assertFalse(any("скоро" in b.text.lower() for row in keyboard.inline_keyboard for b in row))
        self.assertFalse(any("2025" in b.text for row in keyboard.inline_keyboard for b in row))

    def test_title_artist_alias(self):
        track = {"title": "Малиновая Лада", "artist": "GAYAZOV$ BROTHER$",
                 "artist_aliases": ["гаязовы", "гаязов бразерс"]}
        for value in ("МАЛИНОВАЯ ЛАДА", "malinovaya lada", "малиновая лда",
                      "гаязовы - малиновая лада", "Gayazov Brothers Малиновая Лада",
                      "гаязов бразерс малиновая лада"):
            self.assertTrue(matches(value, track), value)
        for value in ("лада", "привет", "", "брат", "a" * 201, "гаязовы", "Gayazov Brother", "гаязов бразерс"):
            self.assertFalse(matches(value, track), value)

    def test_macan_examples(self):
        track = {"title": "ASPHALT 8", "artist": "MACAN"}
        for value in ("макан - асфальт 8", "МАКАН ASPHALT 8", "ASPHALT 8", "асфальт 8", "MACAN — ASPHALT 8"):
            self.assertTrue(matches(value, track), value)
        for value in ("макан", "MACAN", "макан асфальт 9", "ASPHALT 9", "MACAN кино", "Другой артист - ASPHALT 8"):
            self.assertFalse(matches(value, track), value)

    def test_public_state_hides_answer_until_revealed(self):
        class Pair:
            def partner(self, uid):
                return {1: 2, 2: 1}.get(uid)
        ctx = SimpleNamespace(mm=Pair())
        track = {"artist": "MACAN", "title": "ASPHALT 8", "clips": ["secret"] * 6}
        row = {"id": 8, "user_a": 1, "user_b": 2, "question_index": 0,
               "status": "active", "question_ids": json.dumps([track] * 5),
               "answer_a": 0, "answer_b": 1, "music_wrong_a": 5,
               "music_wrong_b": 2, "music_winner_id": 0, "music_round_reward": 0,
               "reward_total_a": 0, "reward_total_b": 0, "music_guesses_a": json.dumps(["мой ответ"]), "music_guesses_b": json.dumps(["секрет собеседника"])}
        a, b = public_state(ctx, row, 1), public_state(ctx, row, 2)
        self.assertEqual(a["reveal"]["title"], "ASPHALT 8")
        self.assertFalse(a["can_guess"])
        self.assertIsNone(b["reveal"])
        self.assertEqual(a["guesses"], ["мой ответ"])
        self.assertEqual(b["guesses"], ["секрет собеседника"])
        self.assertNotIn("секрет собеседника", json.dumps(a, ensure_ascii=False))
        self.assertTrue(b["can_guess"])
        self.assertFalse(b["partner_requested"])
        self.assertNotIn("secret", json.dumps(b))
        row.update(status="round_done", music_winner_id=2, music_round_reward=50)
        self.assertEqual(public_state(ctx, row, 2)["reward"], 50)
        self.assertTrue(public_state(ctx, row, 1)["can_next_round"])

    def test_autocomplete_is_catalog_based(self):
        tracks = [{"artist": "MACAN", "title": "ASPHALT 8"},
                  {"artist": "MACAN", "title": "Кино"},
                  {"artist": "Другой", "title": "Песня"}]
        _suggestion_index.cache_clear()
        try:
            with patch("anonchat.music_game.requested_tracks", return_value=tracks):
                self.assertEqual(suggest_tracks("м"), [])
                self.assertEqual(suggest_tracks("макан"), tracks[:2])
                self.assertEqual(suggest_tracks("асфальт"), tracks[:1])
                self.assertEqual(suggest_tracks("МАКАН ASPHALT 8"), tracks[:1])
                self.assertEqual(suggest_tracks("несуществующий"), [])
        finally:
            _suggestion_index.cache_clear()

    def test_normalization(self):
        self.assertEqual(normalize(" Ёлка!!! "), "елка")
        self.assertEqual(transliterate("моя песня"), "moya pesnya")


class MusicDatabase(unittest.IsolatedAsyncioTestCase):
    async def test_simultaneous_guess_and_shared_limit(self):
        class Bot:
            async def send_message(self, *args, **kwargs):
                pass
        class Pair:
            def partner(self, uid):
                return {991001: 991002, 991002: 991001}.get(uid)
        with tempfile.TemporaryDirectory() as tmp:
            db = await Database(Path(tmp) / "music.db").start()
            try:
                for uid in (991001, 991002):
                    await db.ensure_user(uid, f"test{uid}", "Test")
                track = {"title": "Малиновая Лада", "artist": "Test",
                         "clips": ["file_id:dummy"] * 6}
                now = int(time.time())
                cur = await db.db.execute(
                    "INSERT INTO battle_games(user_a,user_b,inviter_id,game_type,status,question_ids,answer_a,answer_b,created_at,updated_at) VALUES (?,?,?,'music','active',?,0,0,?,?)",
                    (991001, 991002, 991001, json.dumps([track] * 5), now, now))
                await db.db.commit()
                def ctx(uid):
                    return SimpleNamespace(user_id=uid, db=db, mm=Pair(), bot=Bot())
                await asyncio.gather(guess(ctx(991001), 991002, "малиновая лада"),
                                     guess(ctx(991002), 991001, "малиновая лада"))
                row = await db.get_battle(cur.lastrowid)
                self.assertEqual(row["status"], "round_done")
                self.assertEqual(row["reward_total_a"] + row["reward_total_b"], 1)
                total = await db.game_xp_today(991001) + await db.game_xp_today(991002)
                self.assertEqual(total, await db.effective_xp_reward(50))
            finally:
                await db.close()


    async def test_skip_immediately_advances_both_and_ignores_stale_buttons(self):
        class Bot:
            def __init__(self):
                self.messages = []
            async def send_message(self, uid, body, **kwargs):
                self.messages.append((uid, body, kwargs))
        class Pair:
            def partner(self, uid):
                return {991001: 991002, 991002: 991001}.get(uid)
        with tempfile.TemporaryDirectory() as tmp:
            db = await Database(Path(tmp) / "music.db").start()
            try:
                for uid in (991001, 991002):
                    await db.ensure_user(uid, f"test{uid}", "Test")
                track = {"title": "Test", "artist": "Test", "clips": ["file_id:dummy"] * 6}
                now = int(time.time())
                cur = await db.db.execute(
                    "INSERT INTO battle_games(user_a,user_b,inviter_id,game_type,status,question_ids,answer_a,answer_b,created_at,updated_at) VALUES (?,?,?,'music','active',?,0,0,?,?)",
                    (991001, 991002, 991001, json.dumps([track] * 5), now, now))
                gid = cur.lastrowid
                await db.db.commit()
                ctx = SimpleNamespace(db=db, mm=Pair(), bot=Bot(), cfg=SimpleNamespace(
                    miniapp_enabled=True, miniapp_url="https://example.com"))
                async with lock(991001, 991002):
                    self.assertEqual(await vote_next(ctx, 991001, gid, 0, 0), ("advanced", 1))
                    self.assertEqual(await vote_next(ctx, 991001, gid, 0, 0), ("stale", 0))
                    self.assertEqual(len(ctx.bot.messages), 2)
                    first = await db.get_battle(gid)
                    self.assertEqual(first["music_wrong_a"], 1)
                    self.assertEqual(first["music_wrong_b"], 0)
                    self.assertEqual(json.loads(first["music_guesses_a"]), ["Пропуск"])
                    self.assertEqual({m[0] for m in ctx.bot.messages}, {991001, 991002})
                    self.assertTrue(all("3 сек." in m[1] for m in ctx.bot.messages))
                    self.assertEqual(await vote_next(ctx, 991002, gid, 0, 0, from_player=True), ("advanced", 1))
                    self.assertEqual(len(ctx.bot.messages), 2)
                    self.assertEqual(await vote_next(ctx, 991002, gid, 0, 1), ("advanced", 2))
                    self.assertEqual(len(ctx.bot.messages), 4)
                    self.assertTrue(all("5 сек." in m[1] for m in ctx.bot.messages[-2:]))
                row = await db.get_battle(gid)
                self.assertEqual(row["answer_a"], 2)
                self.assertEqual(row["answer_b"], 0)
                self.assertEqual(row["music_wrong_a"], 1)
                self.assertEqual(row["music_wrong_b"], 1)
                self.assertEqual(json.loads(row["music_guesses_b"]), ["Пропуск"])
                # A fifth spent attempt eliminates only the player who skipped.
                await db.db.execute("UPDATE battle_games SET music_wrong_a=4 WHERE id=?", (gid,))
                await db.db.commit()
                async with lock(991001, 991002):
                    self.assertEqual(await vote_next(ctx, 991001, gid, 0, 2), ("advanced", 3))
                    fresh = await db.get_battle(gid)
                    self.assertEqual(fresh["music_wrong_a"], 5)
                    self.assertEqual(fresh["music_wrong_b"], 1)
                    self.assertEqual(fresh["status"], "active")
                    self.assertFalse(public_state(ctx, fresh, 991001)["can_guess"])
                    self.assertTrue(public_state(ctx, fresh, 991002)["can_guess"])
                    self.assertIsNone(public_state(ctx, fresh, 991002)["reveal"])
                    self.assertEqual(await vote_next(ctx, 991001, gid, 0, 3), ("stale", 3))
            finally:
                await db.close()


    async def test_final_clip_skip_requires_both_players(self):
        class Bot:
            def __init__(self):
                self.messages = []
            async def send_message(self, uid, body, **kwargs):
                self.messages.append((uid, body, kwargs))
        class Pair:
            def partner(self, uid):
                return {991001: 991002, 991002: 991001}.get(uid)
        with tempfile.TemporaryDirectory() as tmp:
            db = await Database(Path(tmp) / "music.db").start()
            try:
                for uid in (991001, 991002):
                    await db.ensure_user(uid, f"test{uid}", "Test")
                track = {"title": "ASPHALT 8", "artist": "MACAN", "clips": ["file_id:dummy"] * 6}
                now = int(time.time())
                for resolve_by_guess in (False, True):
                    cur = await db.db.execute(
                        "INSERT INTO battle_games(user_a,user_b,inviter_id,game_type,status,question_ids,answer_a,answer_b,created_at,updated_at) VALUES (?,?,?,'music','active',?,5,0,?,?)",
                        (991001, 991002, 991001, json.dumps([track] * 5), now, now))
                    gid = cur.lastrowid
                    await db.db.commit()
                    ctx = SimpleNamespace(db=db, mm=Pair(), bot=Bot(), user_id=991002,
                                          cfg=SimpleNamespace(miniapp_enabled=True, miniapp_url="https://example.com"))
                    async with lock(991001, 991002):
                        self.assertEqual(await vote_next(ctx, 991001, gid, 0, 5), ("waiting", 5))
                        self.assertEqual(await vote_next(ctx, 991001, gid, 0, 5), ("waiting", 5))
                        row = await db.get_battle(gid)
                        self.assertEqual(row["status"], "active")
                        self.assertEqual(row["music_wrong_a"], 1)
                        self.assertEqual(row["music_wrong_b"], 0)
                        self.assertTrue(public_state(ctx, row, 991001)["requested"])
                        self.assertTrue(public_state(ctx, row, 991002)["partner_requested"])
                        self.assertIsNone(public_state(ctx, row, 991002)["reveal"])
                        if not resolve_by_guess:
                            self.assertEqual(await vote_next(ctx, 991002, gid, 0, 5), ("resolved", 5))
                    if resolve_by_guess:
                        self.assertTrue(await guess(ctx, 991001, "ASPHALT 8"))
                    row = await db.get_battle(gid)
                    self.assertEqual(row["status"], "round_done")
                    self.assertEqual(row["music_winner_id"], 991002 if resolve_by_guess else 0)
                    self.assertEqual(row["music_wrong_b"], 0 if resolve_by_guess else 1)
                    await db.cancel_battle(gid)
            finally:
                await db.close()

    async def test_five_wrong_attempts_each(self):
        class Bot:
            def __init__(self):
                self.messages = []
            async def send_message(self, uid, body, **kwargs):
                self.messages.append((uid, body, kwargs))
        class Pair:
            def partner(self, uid):
                return {991001: 991002, 991002: 991001}.get(uid)
        with tempfile.TemporaryDirectory() as tmp:
            db = await Database(Path(tmp) / "music.db").start()
            try:
                for uid in (991001, 991002):
                    await db.ensure_user(uid, f"test{uid}", "Test")
                track = {"title": "Малиновая Лада", "artist": "Test", "clips": ["file_id:dummy"] * 6}
                now = int(time.time())
                cur = await db.db.execute(
                    "INSERT INTO battle_games(user_a,user_b,inviter_id,game_type,status,question_ids,answer_a,answer_b,created_at,updated_at) VALUES (?,?,?,'music','active',?,0,0,?,?)",
                    (991001, 991002, 991001, json.dumps([track] * 5), now, now))
                gid = cur.lastrowid
                await db.db.commit()
                bot = Bot()
                def ctx(uid):
                    return SimpleNamespace(user_id=uid, db=db, mm=Pair(), bot=bot, cfg=SimpleNamespace(
                        miniapp_enabled=True, miniapp_url="https://example.com"))
                for _ in range(5):
                    self.assertTrue(await guess(ctx(991001), 991002, "ошибка"))
                row = await db.get_battle(gid)
                self.assertEqual(row["music_wrong_a"], 5)
                self.assertEqual(json.loads(row["music_guesses_a"]), ["ошибка"] * 5)
                self.assertEqual(json.loads(row["music_guesses_b"]), [])
                self.assertEqual(row["status"], "active")
                self.assertTrue(any(uid == 991002 and "Вы ещё в игре" in body for uid, body, _ in bot.messages))
                self.assertFalse(any(uid == 991002 and track["title"] in body for uid, body, _ in bot.messages))
                await guess(ctx(991001), 991002, track["title"])
                self.assertEqual((await db.get_battle(gid))["status"], "active")
                for _ in range(5):
                    await guess(ctx(991002), 991001, "ошибка")
                row = await db.get_battle(gid)
                self.assertEqual(row["status"], "round_done")
                self.assertEqual(row["music_wrong_b"], 5)
                self.assertEqual(await db.game_xp_today(991001) + await db.game_xp_today(991002), 0)
                self.assertTrue(any(uid == 991002 and track["title"] in body for uid, body, _ in bot.messages))
            finally:
                await db.close()


if __name__ == "__main__":
    unittest.main()
