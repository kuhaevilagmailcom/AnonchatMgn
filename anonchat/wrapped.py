"""Personal 2026 recap and short-lived anonymous story cards."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import io
import json
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from aiohttp import web
from PIL import Image, ImageDraw, ImageFont

YEAR = 2026
TZ = timezone(timedelta(hours=5))
START = int(datetime(YEAR, 1, 1, tzinfo=TZ).timestamp())
END = int(datetime(YEAR + 1, 1, 1, tzinfo=TZ).timestamp())
LAUNCH = int(datetime(YEAR, 12, 1, tzinfo=TZ).timestamp())
CAPTION = "Мои итоги года в @AnonChatMgn_Bot"
# Stable order shared by the PNG and the signed payload.
TILES = (
    ("messages", "Сообщения", "", "#3554ff", "#ffffff"),
    ("dialogs", "Диалоги", "", "#ffbd19", "#171717"),
    ("ratings", "Положительные", "оценки", "#ff4488", "#ffffff"),
    ("referrals", "Приглашения", "", "#ff593e", "#ffffff"),
    ("games", "Игры", "", "#7b42f5", "#ffffff"),
    ("battle_games", "Битва мнений", "", "#ffd9e8", "#171717"),
    ("number_games", "Числа", "", "#f9ee68", "#171717"),
    ("achievements", "Достижения", "", "#c6b8ff", "#171717"),
    ("best_streak", "Серия, дни", "", "#ff593e", "#ffffff"),
    ("member_days", "В АНОНЕ, дни", "", "#86dcff", "#171717"),
    ("longest_minutes", "Рекорд, мин", "за 90 дней", "#ffbd19", "#171717"),
    ("total_minutes", "Общение, мин", "за 90 дней", "#3554ff", "#ffffff"),
)
KEYS = tuple(tile[0] for tile in TILES)
TTL = 600


def available(now=None):
    return LAUNCH <= (time.time() if now is None else now) < END


async def recap(server, uid, row):
    # Lifetime counters are exact for profiles created during 2026 only.
    created = int(row["created_at"] or 0)
    if not available() or not START <= created < END:
        return None
    engagement = await server.db.engagement_state(uid)
    invited = await server.db._fetchone(
        "SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND created_at>=? AND created_at<?",
        (uid, START, END),
    )
    now = int(time.time())
    recent = await server.db._fetchone(
        """SELECT COALESCE(MAX(MAX(0,ended_at-started_at)),0) AS longest,
                  COALESCE(SUM(MAX(0,ended_at-started_at)),0) AS total
           FROM matches WHERE ended_at>=? AND ended_at<=?
           AND (user_a=? OR user_b=?)""",
        (max(START, now - 90 * 86400), now, uid, uid),
    )
    try:
        unlocked = json.loads(engagement["achievements"] or "[]")
        achievements = len(unlocked) if isinstance(unlocked, list) else 0
    except (ValueError, TypeError):
        achievements = 0
    values = {
        "messages": int(row["messages"] or 0),
        "dialogs": int(row["dialogs"] or 0),
        "games": int(engagement["games_total"] or 0),
        "best_streak": int(engagement["best_streak"] or 0),
        "ratings": int(row["good_ratings"] or 0),
        "referrals": int(invited["n"] or 0),
        "battle_games": int(engagement["battle_games_total"] or 0),
        "number_games": int(engagement["number_games_total"] or 0),
        "achievements": achievements,
        "member_days": max(0, (datetime.fromtimestamp(now, TZ).date()
                               - datetime.fromtimestamp(created, TZ).date()).days),
        "longest_minutes": int(recent["longest"] or 0) // 60,
        "total_minutes": int(recent["total"] or 0) // 60,
    }
    return {key: max(0, value) for key, value in values.items()}


def sign_card(secret, values, now=None):
    expires = int(time.time() if now is None else now) + TTL
    raw = json.dumps([expires, *[int(values[key]) for key in KEYS]],
                     separators=(",", ":")).encode()
    data = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    sig = hmac.new(secret.encode(), ("wrapped2026-v2:" + data).encode(), hashlib.sha256).hexdigest()
    return data + "." + sig


def read_card(secret, token, now=None):
    if len(token) > 400:
        raise ValueError("invalid token")
    data, sig = token.split(".", 1)
    expected = hmac.new(secret.encode(), ("wrapped2026-v2:" + data).encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise ValueError("invalid signature")
    values = json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))
    ts = int(time.time() if now is None else now)
    if not isinstance(values, list) or len(values) != len(KEYS) + 1 or any(type(v) is not int for v in values):
        raise ValueError("invalid values")
    if not ts <= values[0] <= ts + TTL or any(v < 0 or v > 10**12 for v in values[1:]):
        raise ValueError("expired or invalid values")
    return dict(zip(KEYS, values[1:]))


def story_png(values, font_path):
    image = Image.new("RGB", (1080, 1920), "#141419")
    draw = ImageDraw.Draw(image)

    def font(size):
        for path in (str(font_path), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
        return ImageFont.load_default(size=size)

    def text(x, y, value, size, color="#ffffff", max_width=900):
        f = font(size)
        while draw.textlength(value, font=f) > max_width and size > 20:
            size -= 4
            f = font(size)
        draw.text((x, y), value, fill=color, font=f, anchor="lt")

    text(66, 122, "АНОН МГН / ИТОГИ ГОДА", 36)
    text(60, 203, "МОЙ 2026.", 140)
    # Twelve equally sized square tiles. Leave safe space for Telegram UI.
    size = 300
    gap = 18
    for i, (key, label, sub, bg, fg) in enumerate(TILES):
        x = 72 + (i % 3) * (size + gap)
        y = 410 + (i // 3) * (size + gap)
        draw.rounded_rectangle((x, y, x + size, y + size), radius=38, fill=bg)
        text(x + 24, y + 34, label, 31, fg, size - 48)
        if sub:
            text(x + 24, y + 73, sub, 25, fg, size - 48)
        text(x + 24, y + 174, format(values[key], ",").replace(",", " "),
             68, fg, size - 48)
    text(72, 1735, "@AnonChatMgn_Bot", 41)
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=False)
    return out.getvalue()


def install_wrapped_routes(app, server):
    async def get_recap(request):
        uid, _, row = await server._auth(request)
        values = await recap(server, uid, row)
        return web.json_response({"available": values is not None, "year": YEAR, "stats": values})

    async def share(request):
        uid, _, row = await server._auth(request)
        values = await recap(server, uid, row)
        if values is None:
            raise web.HTTPNotFound()
        token = sign_card(server.cfg.bot_token, values)
        return web.json_response({"media_url": "/api/miniapp/wrapped/story/" + token + ".png",
                                  "caption": CAPTION})

    async def media(request):
        try:
            values = read_card(server.cfg.bot_token, request.match_info["token"])
        except (ValueError, TypeError, UnicodeError):
            raise web.HTTPNotFound()
        font_path = Path(server.web_dir) / "stats/assets/fonts/Bounded.ttf"
        data = await asyncio.to_thread(story_png, values, font_path)
        return web.Response(body=data, content_type="image/png",
                            headers={"Content-Disposition": 'inline; filename="anon-mgn-2026.png"'})

    app.router.add_get("/api/miniapp/wrapped", get_recap)
    app.router.add_post("/api/miniapp/wrapped/share", share)
    app.router.add_get("/api/miniapp/wrapped/story/{token}.png", media)
