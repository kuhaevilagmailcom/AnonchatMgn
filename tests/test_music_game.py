import unittest
import asyncio
import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from anonchat.db import Database
from anonchat.music_game import guess, vote_next, lock

from anonchat.music_game import matches, normalize, transliterate


class MusicAnswers(unittest.TestCase):
    def test_title_artist_alias(self):
        track = {"title": "Малиновая Лада", "artist": "GAYAZOV$ BROTHER$",
                 "aliases": ["гаязовы", "гаязов бразерс"]}
        for value in ("МАЛИНОВАЯ ЛАДА", "malinovaya lada", "малиновая лда",
                      "гаязовы", "Gayazov Brother", "гаязов бразерс"):
            self.assertTrue(matches(value, track), value)
        for value in ("лада", "привет", "", "брат", "a" * 201):
            self.assertFalse(matches(value, track), value)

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


    async def test_next_request_once_and_player_acceptance(self):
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
                    self.assertEqual(await vote_next(ctx, 991001, gid, 0, 0), ("waiting", 0))
                    self.assertEqual(await vote_next(ctx, 991001, gid, 0, 0), ("waiting", 0))
                    self.assertEqual(len(ctx.bot.messages), 1)
                    uid, body, kwargs = ctx.bot.messages[0]
                    self.assertEqual(uid, 991002)
                    self.assertIn("Собеседник хочет следующий отрывок", body)
                    self.assertIn("&next=1", kwargs["reply_markup"].inline_keyboard[0][0].web_app.url)
                    self.assertEqual(await vote_next(ctx, 991002, gid, 0, 0, from_player=True), ("advanced", 1))
                    self.assertEqual(await vote_next(ctx, 991002, gid, 0, 0, from_player=True), ("advanced", 1))
                    self.assertEqual(len(ctx.bot.messages), 2)
                    self.assertEqual(ctx.bot.messages[-1][0], 991001)
                row = await db.get_battle(gid)
                self.assertEqual(row["answer_a"], 1)
                self.assertEqual(row["answer_b"], 0)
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
