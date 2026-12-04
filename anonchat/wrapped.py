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
KEYS = ("messages", "dialogs", "games", "best_streak")
TTL = 600


def available(now=None):
    return LAUNCH <= (time.time() if now is None else now) < END


async def recap(server, uid, row):
    # Lifetime counters are exact for profiles created during 2026 only.
    created = int(row["created_at"] or 0)
    if not available() or not START <= created < END:
        return None
    engagement = await server.db.engagement_state(uid)
    values = {
        "messages": int(row["messages"] or 0),
        "dialogs": int(row["dialogs"] or 0),
        "games": int(engagement["games_total"] or 0),
        "best_streak": int(engagement["best_streak"] or 0),
    }
    return {key: max(0, value) for key, value in values.items()}


def sign_card(secret, values, now=None):
    expires = int(time.time() if now is None else now) + TTL
    raw = json.dumps([expires, *[int(values[key]) for key in KEYS]],
                     separators=(",", ":")).encode()
    data = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    sig = hmac.new(secret.encode(), ("wrapped2026:" + data).encode(), hashlib.sha256).hexdigest()
    return data + "." + sig


def read_card(secret, token, now=None):
    if len(token) > 400:
        raise ValueError("invalid token")
    data, sig = token.split(".", 1)
    expected = hmac.new(secret.encode(), ("wrapped2026:" + data).encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise ValueError("invalid signature")
    values = json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))
    ts = int(time.time() if now is None else now)
    if not isinstance(values, list) or len(values) != 5 or any(type(v) is not int for v in values):
        raise ValueError("invalid values")
    if not ts <= values[0] <= ts + TTL or any(v < 0 or v > 10**12 for v in values[1:]):
        raise ValueError("expired or invalid values")
    return dict(zip(KEYS, values[1:]))


def story_png(values, font_path):
    image = Image.new("RGB", (1080, 1920), "#2946ff")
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

    text(90, 150, "АНОН МГН", 44)
    text(90, 265, "МОЙ", 94)
    text(80, 380, "2026.", 240)
    for i, (key, label) in enumerate(zip(KEYS, ("Сообщения", "Диалоги", "Игры", "Лучшая серия, дни"))):
        y = 735 + i * 210
        draw.rounded_rectangle((76, y, 1004, y + 180), radius=42, fill="#ffffff")
        text(120, y + 24, label, 38, "#2946ff", 840)
        text(120, y + 79, format(values[key], ",").replace(",", " "), 73, "#151515", 840)
    text(90, 1680, "@AnonChatMgn_Bot", 45)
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
