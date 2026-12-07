"""Tests for recap availability and signed Telegram story media."""
import asyncio
import io
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from PIL import Image
from anonchat.wrapped import START, LAUNCH, END, TTL, KEYS, available, recap, sign_card, read_card, story_png, story_details


class WrappedTests(unittest.TestCase):
    def setUp(self):
        self.values = {
            "messages": 12847, "dialogs": 384, "ratings": 96, "referrals": 7,
            "games": 42, "battle_games": 25, "number_games": 17, "achievements": 3,
            "best_streak": 18, "member_days": (LAUNCH - START) // 86400,
            "longest_minutes": 342, "total_minutes": 1734,
        }
        self.assertEqual(set(self.values), set(KEYS))

    def test_window(self):
        self.assertFalse(available(LAUNCH - 1))
        self.assertTrue(available(LAUNCH))
        self.assertTrue(available(END - 1))
        self.assertFalse(available(END))

    def test_signature_and_expiry(self):
        token = sign_card("test", self.values, now=LAUNCH)
        self.assertEqual(read_card("test", token, now=LAUNCH), self.values)
        with self.assertRaises(ValueError):
            read_card("different", token, now=LAUNCH)
        with self.assertRaises(ValueError):
            read_card("test", token, now=LAUNCH + TTL + 1)
        with self.assertRaises(ValueError):
            read_card("test", token[:-1] + ("0" if token[-1] != "0" else "1"), now=LAUNCH)

    def test_real_counters(self):
        server = SimpleNamespace(db=SimpleNamespace(engagement_state=AsyncMock(return_value={
            "games_total": 42, "best_streak": 18, "battle_games_total": 25,
            "number_games_total": 17, "achievements": '["a","b","c"]'
        }), _fetchone=AsyncMock(side_effect=[{"n": 7}, {"longest": 342 * 60, "total": 1734 * 60}])))
        row = {"created_at": START, "messages": 12847, "dialogs": 384, "good_ratings": 96}
        with patch("anonchat.wrapped.time.time", return_value=LAUNCH):
            self.assertEqual(asyncio.run(recap(server, 123, row)), self.values)
            row["created_at"] = START - 1
            self.assertIsNone(asyncio.run(recap(server, 123, row)))
        with patch("anonchat.wrapped.time.time", return_value=END):
            self.assertIsNone(asyncio.run(recap(server, 123, row)))

    def test_story_details(self):
        server = SimpleNamespace(db=SimpleNamespace(_fetchone=AsyncMock(side_effect=[
            {"max_messages": 712}, {"best_day": 965}
        ])))
        with patch("anonchat.wrapped.time.time", return_value=LAUNCH):
            details = asyncio.run(story_details(server, 123, {"xp": 456}, self.values))
        self.assertEqual(details["average_per_day"], round(12847 / (self.values["member_days"] + 1)))
        self.assertEqual(details["max_dialog_messages"], 712)
        self.assertEqual(details["best_day_messages"], 965)
        self.assertEqual(details["crystal_balance"], 456)
        self.assertEqual(details["rank"]["title"], "Легенда")
        self.assertEqual(len(server.db._fetchone.await_args_list), 2)

    def test_start_menu_button(self):
        from anonchat import keyboards as K

        for nft_active in (False, True):
            with patch("anonchat.keyboards.wrapped_available", return_value=True):
                keyboard = K.menu_keyboard("free", nft_active=nft_active, poll_active=True, admin=True, wrapped_seen=False)
                rows = keyboard.inline_keyboard
                self.assertEqual([b.text for b in rows[0]], ["Начать общение"])
                self.assertEqual([b.text for b in rows[1]], ["Итоги года"])
                self.assertEqual(rows[1][0].url, K.WRAPPED_PUBLIC_URL)
                self.assertEqual(rows[1][0].callback_data, None)
                self.assertFalse(any(b.text == "Итоги года" for row in K.menu_keyboard("free", wrapped_seen=True).inline_keyboard for b in row))
                self.assertEqual(rows[-1][0].text, "Панель модератора")
                if nft_active:
                    self.assertEqual([b.text for b in rows[2]], ["Розыгрыш"])
                for status in ("paired", "queued"):
                    self.assertFalse(any(b.text == "Итоги года" for row in K.menu_keyboard(status).inline_keyboard for b in row))
            with patch("anonchat.keyboards.wrapped_available", return_value=False):
                self.assertFalse(any(b.text == "Итоги года" for row in K.menu_keyboard("free", nft_active=nft_active, wrapped_seen=False).inline_keyboard for b in row))

    def test_one_view_per_account_and_year(self):
        import tempfile
        from anonchat.db import Database
        async def run():
            with tempfile.TemporaryDirectory() as tmp:
                db = await Database(Path(tmp) / "wrapped.db").start()
                try:
                    self.assertFalse(await db.wrapped_seen(11))
                    claims = await asyncio.gather(db.claim_wrapped(11), db.claim_wrapped(11))
                    self.assertEqual(sorted(claims), [False, True])
                    self.assertTrue(await db.wrapped_seen(11))
                    self.assertFalse(await db.wrapped_seen(12))
                    self.assertTrue(await db.claim_wrapped(12))
                    self.assertTrue(await db.claim_wrapped(11, 2027))
                finally:
                    await db.close()
        asyncio.run(run())

    def test_png(self):
        data = story_png(self.values, Path("miniapp/web/stats/assets/fonts/Bounded.ttf"))
        with Image.open(io.BytesIO(data)) as img:
            self.assertEqual(img.format, "PNG")
            self.assertEqual(img.size, (1080, 1920))
            img.verify()


if __name__ == "__main__":
    unittest.main()
