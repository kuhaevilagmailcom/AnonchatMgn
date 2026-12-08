"""Telegram-only song duel. Catalog contains explicitly cleared audio only."""
from __future__ import annotations

import asyncio
import html
import json
import logging
import os
import random
import re
import time
import unicodedata
import weakref
from difflib import SequenceMatcher
from pathlib import Path

from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo, LinkPreviewOptions
from urllib.parse import urlsplit

from . import dice_duels as DD, word_game as WG, keyboards as K
from .music_requested import requested_keys, is_requested, requested_tracks, discovery_revision
from .music_categories import CATEGORIES, catalog_metadata, enrich_track, category_pool, category_title
from functools import lru_cache
from .pack import ICONS
from . import live_chat

log = logging.getLogger(__name__)
DURATIONS = (1, 3, 5, 10, 15, 30)
REWARDS = (50, 40, 30, 20, 10, 5, 5)
ROUNDS = 5
MAX_WRONG = 5
ANSWER_RULES = (
    "🎧 <b>Угадай песню</b>\n\n"
    "Слушай и отвечай в Mini App. В чате — просто общайся.\n\n"
    "🎮 5 раундов · 5 попыток на раунд\nПропуск — минус 1 попытка.\n"
    "⚡ Кто первым угадает — победил!\n\n"
    "<i>Например: MACAN — ASPHALT 8 или просто Асфальт 8.</i>"
)
_locks = weakref.WeakValueDictionary()
_file_ids: dict[str, str] = {}


def lock(a: int, b: int):
    key = tuple(sorted((a, b)))
    result = _locks.get(key)
    if result is None:
        result = asyncio.Lock()
        _locks[key] = result
    return result


def catalog_path() -> Path:
    return Path(os.getenv("MUSIC_CATALOG", "data/music/catalog.json")).resolve()


def load_catalog() -> list[dict]:
    """Fail closed: every song must have six licensed, pre-cut clips."""
    try:
        raw = json.loads(catalog_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    out, seen = [], set()
    wanted = requested_keys()
    tags, years = catalog_metadata(catalog_path().parent)
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        title, artist = entry.get("title"), entry.get("artist")
        if not isinstance(title, str) or not isinstance(artist, str):
            continue
        if not title.strip() or not artist.strip() or len(title) > 200 or len(artist) > 200:
            continue
        if not is_requested(entry, wanted):
            continue
        if entry.get("permission_confirmed") is not True:
            continue
        if entry.get("provider") == "yandex_preview" and os.getenv("MUSIC_YANDEX_PREVIEWS", "true").lower() not in {"1", "true", "yes"}:
            continue
        clips = entry.get("clips")
        if not isinstance(clips, list) or len(clips) not in (6, 7):
            continue
        if len(clips) == 7 and entry.get("full_track_permission") is not True:
            continue
        valid = True
        for clip in clips:
            if not isinstance(clip, str) or not clip:
                valid = False
                break
            if clip.startswith("file_id:"):
                if not clip[8:]:
                    valid = False
                    break
            else:
                p = (catalog_path().parent / clip).resolve()
                if not p.is_relative_to(catalog_path().parent) or not p.is_file() or p.suffix.lower() != ".ogg":
                    valid = False
                    break
        key = (normalize(title), normalize(artist))
        if not valid or key in seen:
            continue
        seen.add(key)
        aliases = entry.get("aliases", [])
        if not isinstance(aliases, list):
            aliases = []
        out.append(enrich_track({"title": title, "artist": artist, "clips": clips,
                    "release_year": entry.get("release_year"),
                    "aliases": [a for a in aliases if isinstance(a, str) and 0 < len(a) <= 200],
                    "title_aliases": [a for a in (entry.get("title_aliases") or []) if isinstance(a, str) and 0 < len(a) <= 200] if isinstance(entry.get("title_aliases"), list) else [],
                    "artist_aliases": [a for a in (entry.get("artist_aliases") or []) if isinstance(a, str) and 0 < len(a) <= 200] if isinstance(entry.get("artist_aliases"), list) else [],
                    "credit": str(entry.get("credit", ""))[:300],
                    "license": str(entry.get("license", ""))[:100],
                    "source_url": str(entry.get("source_url", ""))[:500],
                    "provider": str(entry.get("provider", ""))[:60]}, tags, years))
    return out


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    return " ".join(re.findall(r"[a-zа-я0-9]+", value))


def transliterate(value: str) -> str:
    table = dict(zip("абвгдезийклмнопрстуфхцчшщъыьэюя",
                     ("a","b","v","g","d","e","z","i","y","k","l","m","n","o","p","r","s","t","u","f","kh","ts","ch","sh","shch","","y","","e","yu","ya")))
    table["ж"] = "zh"
    return "".join(table.get(c, c) for c in normalize(value))


def sound_key(value: str) -> str:
    """Common Cyrillic/Latin spelling variants; not a translation engine."""
    value = transliterate(value)
    value = value.replace("ph", "f")
    value = re.sub(r"c(?=[aou])", "k", value)
    value = re.sub(r"c(?=[iey])", "s", value)
    return value


def same_answer(guess: str, target: str) -> bool:
    guess, target = normalize(guess), normalize(target)
    if not guess or not target:
        return False
    for a, b in ((guess, target), (transliterate(guess), transliterate(target)),
                 (sound_key(guess), sound_key(target))):
        if a and a == b:
            return True
        # A wrong number must never be treated as a spelling mistake.
        if re.findall(r"\d+", a) != re.findall(r"\d+", b):
            continue
        if min(len(a), len(b)) >= 5 and abs(len(a)-len(b)) <= 2:
            if SequenceMatcher(None, a, b).ratio() >= .86:
                return True
    return False


def matches(text: str, track: dict) -> bool:
    guess = normalize(text)
    if not guess or len(guess) > 200:
        return False
    titles = [track["title"], *track.get("title_aliases", [])]
    artists = [track["artist"], *track.get("artist_aliases", [])]
    if any(same_answer(guess, artist) for artist in artists) and not any(
            normalize(guess) == normalize(title) for title in titles):
        return False
    if any(same_answer(guess, title) for title in titles):
        return True
    # Punctuation is normalized, so both "artist - title" and "artist title" work.
    # Require both parts to match individually; a long artist name cannot mask a wrong title.
    words = guess.split()
    for cut in range(1, len(words)):
        left, right = " ".join(words[:cut]), " ".join(words[cut:])
        if (any(same_answer(left, artist) for artist in artists)
                and any(same_answer(right, title) for title in titles)):
            return True
    return False


@lru_cache(maxsize=1)
def _suggestion_index(revision=0):
    """Index the whole requested playlist, independent of the current answer."""
    rows = []
    for track in requested_tracks():
        artist, title = track["artist"], track["title"]
        forms = tuple((normalize(v), sound_key(v)) for v in
                      (title, artist, artist + " " + title, title + " " + artist))
        rows.append((artist, title, forms))
    return rows


def suggest_tracks(query: str, limit: int = 8):
    q = normalize(query)
    if len(q) < 2 or len(q) > 200:
        return []
    phonetic = sound_key(q)
    found = []
    for artist, title, forms in _suggestion_index(discovery_revision()):
        ranks = []
        for i, (plain, sound) in enumerate(forms):
            for needle, haystack in ((q, plain), (phonetic, sound)):
                if needle == haystack:
                    ranks.append(i)
                elif haystack.startswith(needle):
                    ranks.append(10 + i)
                elif needle in haystack:
                    ranks.append(20 + i)
                elif all(word in haystack.split() for word in needle.split()):
                    ranks.append(30 + i)
        if ranks:
            found.append((min(ranks), artist, title))
    found.sort(key=lambda t: (t[0], normalize(t[1]), normalize(t[2]), t[1], t[2]))
    return [{"artist": artist, "title": title} for _, artist, title in found[:max(1, min(12, limit))]]


def markup(*rows):
    def button(label, data):
        icon, style = "next", "primary"
        if data.startswith("game:music:stop:") or data.startswith("game:music:no:"):
            icon, style = "delete", "danger"
        elif data.startswith("game:music:yes:"):
            icon, style = "check", "success"
        return InlineKeyboardButton(text=label.lstrip("⏩🚪🎵🎧 ").strip(),
                                    callback_data=data, icon_custom_emoji_id=ICONS[icon],
                                    style=style)
    return InlineKeyboardMarkup(inline_keyboard=[
        [button(label, data) for label, data in row] for row in rows
    ])


def category_keyboard(catalog):
    rows = []
    for key, title in CATEGORIES.items():
        count = len(category_pool(catalog, key))
        if count >= ROUNDS:
            rows.append([(f"{title} · {count}", f"game:music:category:{key}")])
    rows.append([("Назад", K.CB_GAMES)])
    return markup(*rows)


def pair(row):
    return int(row["user_a"]), int(row["user_b"])


def current(ctx, row):
    a, b = pair(row)
    return ctx.mm.partner(a) == b and ctx.mm.partner(b) == a


def track_for(row):
    return json.loads(row["question_ids"])[int(row["question_index"])]


async def notify(ctx, row, text, buttons=None):
    for uid in pair(row):
        try:
            await ctx.bot.send_message(uid, text, parse_mode="HTML", reply_markup=buttons)
        except Exception:
            log.warning("Music message delivery failed", exc_info=True)


def player_button(ctx, row, *, accept=False):
    base_url = str(getattr(ctx.cfg, "miniapp_url", "") or "").rstrip("/")
    if not getattr(ctx.cfg, "miniapp_enabled", False) or urlsplit(base_url).scheme != "https":
        return None
    gid, rnd, stage = int(row["id"]), int(row["question_index"]), int(row["answer_a"] or 0)
    suffix = "&next=1" if accept else ""
    return InlineKeyboardButton(
        text="Слушать следующий отрывок" if accept else "Открыть игру",
        icon_custom_emoji_id=ICONS["next"], style="primary",
        web_app=WebAppInfo(url=f"{base_url}/music-player.html?g={gid}&r={rnd}&s={stage}{suffix}"),
    )


async def send_clip(ctx, row, *, advanced=False, exclude_uid=None):
    if not current(ctx, row):
        await ctx.db.cancel_battle(int(row["id"]))
        return
    stage = int(row["answer_a"] or 0)
    track = track_for(row)
    clip = track["clips"][stage]
    gid, rnd = int(row["id"]), int(row["question_index"])
    seconds = f"{DURATIONS[stage]} сек." if stage < len(DURATIONS) else "Полная песня"
    buttons = markup(
        [("Следующий отрывок" if stage + 1 < len(track["clips"]) else "Пропустить трек", f"game:music:skip:{gid}:{rnd}:{stage}")],
        [("🚪 Завершить игру", f"game:music:stop:{gid}")],
    )
    try:
        player = player_button(ctx, row)
        if player:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[player], *buttons.inline_keyboard])
            for uid in pair(row):
                if uid == exclude_uid or wrong_count(row, uid) >= MAX_WRONG:
                    continue
                if not current(ctx, row):
                    raise RuntimeError("Pair ended")
                prefix = "Следующий отрывок готов!\n\n" if advanced else ""
                await ctx.bot.send_message(uid, f"{prefix}🎵 Раунд {rnd+1}/{ROUNDS} · {seconds}\nКатегория: {category_title(track)}\nУгадывай в Mini App. В чате можно свободно общаться.\nПопыток осталось: {MAX_WRONG - wrong_count(row, uid)}/{MAX_WRONG}.", reply_markup=keyboard)
            return
        for uid in pair(row):
            if wrong_count(row, uid) >= MAX_WRONG:
                continue
            if not current(ctx, row):
                raise RuntimeError("Pair ended")
            if clip.startswith("file_id:"):
                media = clip[8:]
            else:
                path = (catalog_path().parent / clip).resolve()
                if not path.is_relative_to(catalog_path().parent):
                    raise ValueError("Invalid catalog path")
                media = _file_ids.get(str(path)) or FSInputFile(path, filename="fragment.ogg")
            sent = await ctx.bot.send_voice(
                uid, media,
                caption=f"🎵 Раунд {rnd+1}/{ROUNDS} · {seconds}\n"
                        "Угадывай песню в Mini App. В чате можно общаться.\n"
                        "Источник и лицензия записи раскрываются после раунда.",
                reply_markup=buttons,
            )
            if not clip.startswith("file_id:") and sent.voice:
                _file_ids[str(path)] = sent.voice.file_id
    except Exception:
        log.warning("Music fragment delivery failed", exc_info=True)
        await ctx.db.cancel_battle(gid)
        await notify(ctx, row, "Не удалось отправить отрывок. Игра остановлена.", K.chat_keyboard())


def wrong_count(row, uid):
    return int(row["music_wrong_a"] if uid == int(row["user_a"]) else row["music_wrong_b"])


def result_buttons(ctx, row, *, waiting=False):
    """Only reveal audio to users allowed to know the answer."""
    gid, rnd = int(row["id"]), int(row["question_index"])
    buttons = []
    cfg = getattr(ctx, "cfg", None)
    base = str(getattr(cfg, "miniapp_url", "") or "").rstrip("/")
    if getattr(cfg, "miniapp_enabled", False) and urlsplit(base).scheme == "https":
        buttons.append([InlineKeyboardButton(text="Послушать песню", icon_custom_emoji_id=ICONS["next"], style="primary", web_app=WebAppInfo(
            url=f"{base}/music-player.html?g={gid}&r={rnd}&s={len(track_for(row)['clips'])-1}&replay=1"
        ))])
    if not waiting and rnd + 1 < ROUNDS:
        buttons.append([InlineKeyboardButton(text="Дальше", callback_data=f"game:music:next:{gid}:{rnd}", icon_custom_emoji_id=ICONS["next"], style="primary")])
    if rnd + 1 < ROUNDS or waiting:
        buttons.append([InlineKeyboardButton(text="Завершить игру", callback_data=f"game:music:stop:{gid}", icon_custom_emoji_id=ICONS["delete"], style="danger")])
    elif not waiting:
        buttons.extend(K.chat_keyboard().inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=buttons) if buttons else K.chat_keyboard()


def track_credit(track):
    """Keep attribution, but do not expose internal catalog notes as result text."""
    url = str(track.get("source_url") or "")
    try:
        valid_url = urlsplit(url).scheme == "https" and bool(urlsplit(url).hostname)
    except ValueError:
        valid_url = False
    label = "Яндекс Музыка" if track.get("provider") == "yandex_preview" or (
        valid_url and urlsplit(url).hostname in ("music.yandex.ru", "music.yandex.com")
    ) else "Источник записи"
    source = f'<a href="{html.escape(url, quote=True)}">{label}</a>' if valid_url else ""
    if label == "Яндекс Музыка":
        return "\n\n" + (f"<i>Источник: {source or label} · превью</i>")
    credit = str(track.get("credit") or "")
    license_name = str(track.get("license") or "")
    if re.fullmatch(r"CC BY (?:2\.0|2\.5|3\.0|4\.0)", license_name):
        license_name = f'<a href="https://creativecommons.org/licenses/by/{license_name[-3:]}/">{license_name}</a>'
    else:
        license_name = html.escape(license_name)
    parts = [part for part in (html.escape(credit), license_name, source) if part]
    return "\n\n<i>" + " · ".join(parts) + " · нарезка/перекодирование</i>" if parts else ""


def result_text(track, outcome, own, other, rnd, *, reward=0, final=False):
    heading = {
        "win": "🎉 Ты угадал первым!",
        "loss": "🎵 Собеседник угадал первым!",
        "none": "❌ Никто не угадал",
    }[outcome]
    body = (f"<b>{heading}</b>\n\n"
            f"🎧 <b>{html.escape(track['artist'])} — {html.escape(track['title'])}</b>\n\n"
            f"Раунд: <b>{rnd + 1}/{ROUNDS}</b>\n"
            f"Счёт: <b>{own}:{other}</b>")
    if outcome == "win":
        body += f"\nНаграда: <b>+{reward} 💎</b>"
    if final:
        body += "\n\n🏁 <b>" + ("Ничья!" if own == other else "Ты победил!" if own > other else "Собеседник победил!") + "</b>"
    return body + track_credit(track)


async def resolve(ctx, row, winner: int | None):
    """Call under pair lock. DB lock is also used by stop/next and cleanup."""
    db = ctx.db
    gid, rnd = int(row["id"]), int(row["question_index"])
    a, b = pair(row)
    stage = int(row["answer_a"] or 0)
    final = rnd + 1 == ROUNDS
    track = track_for(row)
    async with db._number_reward_lock:
        if not current(ctx, row):
            return
        cur = await db.db.execute(
            """UPDATE battle_games SET status=?, reward_total_a=reward_total_a+?,
               reward_total_b=reward_total_b+?, updated_at=?
               WHERE id=? AND game_type='music' AND status='active'
                 AND question_index=? AND answer_a=?""",
            ("finished" if final else "round_done", int(winner == a),
             int(winner == b), int(time.time()), gid, rnd, stage),
        )
        if not cur.rowcount:
            return
        reward = 0
        if winner is not None:
            reward = await db.award_game_xp(
                winner, REWARDS[stage], source="music_game",
                reason=f"Угадай песню · раунд {rnd+1}",
                reference_id=f"{gid}:{rnd}", commit=False,
            )
        await db.db.execute(
            "UPDATE battle_games SET music_winner_id=?,music_round_reward=? WHERE id=?",
            (winner or 0, reward, gid),
        )
        await db.db.commit()
        new = await db.get_battle(gid)
    if new is None:
        return
    sa, sb = int(new["reward_total_a"]), int(new["reward_total_b"])
    buttons = result_buttons(ctx, new)
    for uid in (a, b):
        if not current(ctx, row):
            break
        own, other = (sa, sb) if uid == a else (sb, sa)
        result = ("❌ Вы не угадали. Это был:" if winner is None else
                  f"🎉 Ты угадал первым! +{reward} 💎" if uid == winner else
                  "Собеседник угадал первым!")
        ending = ""
        if final:
            ending = "\n🏁 " + ("Ничья!" if own == other else "Ты победил!" if own > other else "Собеседник победил!")
        live_chat.private(uid, f"{result}\n{track['artist']} — {track['title']}\nСчёт: {own}:{other}{ending}")
        try:
            await ctx.bot.send_message(
                uid, result_text(track, "none" if winner is None else "win" if uid == winner else "loss",
                                 own, other, rnd, reward=reward, final=final),
                parse_mode="HTML", reply_markup=buttons,
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )
        except Exception:
            log.warning("Music result delivery failed", exc_info=True)
    if final:
        for uid in (a, b):
            await db.record_game_engagement(uid, "music", matches=sa if uid == a else sb, total=ROUNDS)


def guess_history(row, uid):
    """Only the current participant's incorrect answers, never the partner's."""
    column = "music_guesses_a" if uid == int(row["user_a"]) else "music_guesses_b"
    try:
        values = json.loads(row[column] or "[]")
        if isinstance(values, list):
            return [str(value)[:200] for value in values[:MAX_WRONG]]
    except (KeyError, IndexError, TypeError, ValueError):
        pass
    return []


async def guess(ctx, partner: int, text: str, *, expected_game=None, expected_round=None) -> bool:
    row = await ctx.db.game_for_pair(ctx.user_id, partner)
    if row is None or row["game_type"] != "music" or row["status"] != "active":
        return False
    if not text.strip():
        return False
    if expected_game is not None and (int(row["id"]) != expected_game or
            int(row["question_index"]) != expected_round):
        return False
    uid, db = ctx.user_id, ctx.db
    async with lock(uid, partner):
        fresh = await db.get_battle(int(row["id"]))
        if (fresh is None or fresh["status"] != "active" or
                fresh["question_index"] != row["question_index"] or not current(ctx, fresh)):
            return True
        if wrong_count(fresh, uid) >= MAX_WRONG:
            live_chat.private(uid, "Ты уже использовал все попытки. Дождись завершения раунда.")
            await ctx.bot.send_message(uid, "Ты уже использовал все попытки. Дождись завершения раунда.")
            return True
        track = track_for(fresh)
        if matches(text, track):
            await resolve(ctx, fresh, uid)
            return True
        col = "music_wrong_a" if uid == int(fresh["user_a"]) else "music_wrong_b"
        history_col = "music_guesses_a" if uid == int(fresh["user_a"]) else "music_guesses_b"
        history = guess_history(fresh, uid)
        history += ["Неверный ответ"] * max(0, wrong_count(fresh, uid) - len(history))
        history.append(text.strip()[:200])
        async with db._number_reward_lock:
            if not current(ctx, fresh):
                return True
            cur = await db.db.execute(
                f"UPDATE battle_games SET {col}={col}+1,{history_col}=?,updated_at=? WHERE id=? AND status='active' AND question_index=? AND {col}<?",
                (json.dumps(history, ensure_ascii=False), int(time.time()), int(fresh["id"]), int(fresh["question_index"]), MAX_WRONG),
            )
            await db.db.commit()
            fresh = await db.get_battle(int(fresh["id"])) if cur.rowcount else None
        if fresh is None:
            return True
        remaining = MAX_WRONG - wrong_count(fresh, uid)
        if remaining:
            live_chat.private(uid, f"❌ Неверно: {text.strip()[:200]}. Осталось попыток: {remaining}/{MAX_WRONG}.")
            await ctx.bot.send_message(uid, f"❌ Неверно. Осталось попыток: {remaining}/{MAX_WRONG}.")
            return True
        partner_bit = 2 if uid == int(fresh["user_a"]) else 1
        final_clip = int(fresh["answer_a"]) + 1 >= len(track["clips"])
        if (wrong_count(fresh, partner) >= MAX_WRONG or
                (final_clip and int(fresh["answer_b"] or 0) & partner_bit)):
            await resolve(ctx, fresh, None)
            return True
        await notify_exhausted(ctx, fresh, uid, partner)
    return True


async def notify_exhausted(ctx, fresh, uid, partner):
    track = track_for(fresh)
    live_chat.private(uid, f"❌ Вы не угадали: {track['artist']} — {track['title']}. Собеседник ещё в игре.")
    live_chat.private(partner, "Собеседник не угадал. Вы ещё в игре!")
    await ctx.bot.send_message(
        uid, "<b>❌ Попытки закончились</b>\n\n"
             f"🎧 <b>{html.escape(track['artist'])} — {html.escape(track['title'])}</b>\n\n"
             "<i>Собеседник ещё в игре.</i>" + track_credit(track),
        parse_mode="HTML", reply_markup=result_buttons(ctx, fresh, waiting=True),
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )
    if current(ctx, fresh):
        await ctx.bot.send_message(
            partner, "<b>🎵 Собеседник не угадал. Вы ещё в игре!</b>\n\n"
                     f"Попыток: <b>{MAX_WRONG - wrong_count(fresh, partner)}/{MAX_WRONG}</b>",
            parse_mode="HTML",
        )


async def vote_next(ctx, uid, gid, rnd, stage, *, from_player=False):
    """Advance clips immediately; finishing the last clip requires both players to give up."""
    db = ctx.db
    row = await db.get_battle(gid)
    if (row is None or row["game_type"] != "music" or row["status"] != "active"
            or uid not in pair(row) or not current(ctx, row)
            or rnd != row["question_index"]):
        return "stale", stage
    if wrong_count(row, uid) >= MAX_WRONG:
        return "stale", stage
    if row["answer_a"] != stage:
        if from_player and row["answer_a"] == stage + 1:
            return "advanced", stage + 1
        return "stale", stage
    last = stage + 1 >= len(track_for(row)["clips"])
    next_stage = stage if last else stage + 1
    a, b = pair(row)
    partner = b if uid == a else a
    bit = 1 if uid == a else 2
    votes = int(row["answer_b"] or 0) if last else 0
    if last and votes & bit:
        return "waiting", stage
    next_votes = votes | bit if last else 0
    col = "music_wrong_a" if uid == int(row["user_a"]) else "music_wrong_b"
    history_col = "music_guesses_a" if uid == int(row["user_a"]) else "music_guesses_b"
    history = guess_history(row, uid)
    history += ["Неверный ответ"] * max(0, wrong_count(row, uid) - len(history))
    history.append("Пропуск")
    async with db._number_reward_lock:
        if not current(ctx, row):
            return "stale", stage
        cur = await db.db.execute(
            f"UPDATE battle_games SET answer_a=?,answer_b=?,{col}={col}+1,{history_col}=?,updated_at=? "
            f"WHERE id=? AND status='active' AND question_index=? AND answer_a=? AND {col}<?",
            (next_stage, next_votes, json.dumps(history, ensure_ascii=False), int(time.time()), gid, rnd, stage, MAX_WRONG),
        )
        await db.db.commit()
        fresh = await db.get_battle(gid) if cur.rowcount else None
    if fresh is None:
        return "stale", stage
    if ((last and (next_votes == 3 or wrong_count(fresh, partner) >= MAX_WRONG))
            or (wrong_count(fresh, uid) >= MAX_WRONG and wrong_count(fresh, partner) >= MAX_WRONG)):
        await resolve(ctx, fresh, None)
        return "resolved", next_stage
    if wrong_count(fresh, uid) >= MAX_WRONG:
        await notify_exhausted(ctx, fresh, uid, partner)
    if last:
        # Keep the round active so the other player can still guess.
        keyboard = markup([("Подтвердить пропуск", f"game:music:skip:{gid}:{rnd}:{stage}")])
        player = player_button(ctx, fresh)
        if player:
            keyboard.inline_keyboard.insert(0, [player])
        try:
            if current(ctx, fresh):
                await ctx.bot.send_message(
                    partner, "🎵 <b>Собеседник хочет пропустить трек.</b>\n\n"
                             "Можешь продолжить угадывать или подтвердить пропуск.",
                    parse_mode="HTML", reply_markup=keyboard,
                )
        except Exception:
            log.warning("Music skip request delivery failed", exc_info=True)
        return "waiting", stage
    await send_clip(ctx, fresh, advanced=True)
    return "advanced", next_stage



def public_state(ctx, row, uid):
    """Only public information for this participant; never return hidden track metadata."""
    a, b = pair(row)
    other = b if uid == a else a
    stage = int(row["answer_a"] or 0)
    rnd = int(row["question_index"])
    status = str(row["status"])
    active = status == "active" and current(ctx, row)
    track = track_for(row)
    exhausted = wrong_count(row, uid) >= MAX_WRONG
    revealed = status in ("round_done", "finished") or (active and exhausted)
    winner = int(row["music_winner_id"] or 0)
    last_clip = stage + 1 >= len(track["clips"])
    bit = 1 if uid == a else 2
    votes = int(row["answer_b"] or 0) if active and last_clip else 0
    return {
        "game": int(row["id"]), "round": rnd, "rounds": ROUNDS, "stage": stage,
        "category": category_title(track),
        "status": status, "connected": current(ctx, row),
        "attempts": MAX_WRONG - wrong_count(row, uid),
        "guesses": guess_history(row, uid),
        "partner_attempts": MAX_WRONG - wrong_count(row, other),
        "score": int(row["reward_total_a"] if uid == a else row["reward_total_b"]),
        "partner_score": int(row["reward_total_b"] if uid == a else row["reward_total_a"]),
        "requested": bool(votes & bit), "partner_requested": bool(votes & (3 ^ bit)),
        "last_clip": last_clip,
        "can_guess": active and not exhausted,
        "can_advance": active and not exhausted,
        "can_next_round": status == "round_done" and current(ctx, row) and rnd + 1 < ROUNDS,
        "reveal": {"artist": track["artist"], "title": track["title"],
                   "stage": len(track["clips"]) - 1} if revealed else None,
        "outcome": ("win" if winner == uid else "loss" if winner else "none") if status in ("round_done", "finished") else None,
        "reward": int(row["music_round_reward"]) if winner == uid and revealed else 0,
    }


async def callback(event, ctx):
    uid = ctx.user_id
    partner = ctx.mm.partner(uid)
    if partner is None:
        await ctx.ack("Сначала найди собеседника", alert=True)
        return
    db = ctx.db
    parts = (event.data or "").split(":")
    action = parts[2] if len(parts) >= 3 else ""
    async with lock(uid, partner):
        if action in ("menu", "category"):
            if WG.active_for_pair(uid, partner) or DD.active_for_pair(ctx.mm, uid, partner):
                await ctx.ack("Сначала заверши текущую игру", alert=True)
                return
            existing = await db.game_for_pair(uid, partner)
            if existing:
                if existing["game_type"] != "music":
                    await ctx.ack("Сначала заверши текущую игру", alert=True)
                    return
                gid = int(existing["id"])
                status = existing["status"]
                await ctx.ack()
                if status == "active":
                    await send_clip(ctx, existing)
                elif status == "round_done":
                    await ctx.reply("🎵 Продолжить игру?", markup(
                        [("Следующая песня", f"game:music:next:{gid}:{existing['question_index']}")],
                        [("Завершить", f"game:music:stop:{gid}")],
                    ))
                elif uid != existing["inviter_id"]:
                    await ctx.reply(f"🎵 <b>Собеседник приглашает сыграть</b>\n\nКатегория: <b>{html.escape(category_title(track_for(existing)))}</b>\n\n" + ANSWER_RULES, markup(
                        [("Играть", f"game:music:yes:{gid}"), ("Не сейчас", f"game:music:no:{gid}")],
                    ))
                else:
                    await ctx.reply(f"🎵 <b>Ожидаем согласия собеседника</b>\n\nКатегория: <b>{html.escape(category_title(track_for(existing)))}</b>\n\n" + ANSWER_RULES, markup(
                        [("Отменить", f"game:music:stop:{gid}")],
                    ))
                return
            if not getattr(ctx.cfg, 'miniapp_enabled', False) or urlsplit(str(getattr(ctx.cfg, 'miniapp_url', '') or '')).scheme != 'https':
                await ctx.ack('Mini App недоступен. Попробуй позже.', alert=True)
                return
            catalog = load_catalog()
            if action == "menu":
                await ctx.ack()
                await ctx.reply(
                    "🎧 <b>Угадай песню</b>\n\nВыбери категорию. В матче будет 5 случайных песен."
                    if len(catalog) >= ROUNDS else
                    "🎧 <b>Угадай песню</b>\n\nМузыкальная база загружается. Попробуй позже.",
                    category_keyboard(catalog),
                )
                return
            category = parts[3] if len(parts) == 4 else ""
            if category not in CATEGORIES:
                await ctx.ack("Категория не найдена", alert=True)
                return
            catalog = category_pool(catalog, category)
            if len(catalog) < ROUNDS:
                await ctx.ack(f"В категории пока {len(catalog)}/{ROUNDS} готовых песен.", alert=True)
                return
            category_label = CATEGORIES[category]
            groups = {}
            for track in catalog:
                groups.setdefault(normalize(track["artist"]), []).append(track)
            if len(groups) >= ROUNDS:
                selected = [random.choice(group) for group in random.sample(list(groups.values()), ROUNDS)]
            else:
                selected = random.sample(catalog, ROUNDS)
            selected = [{**track, 'game_category': category} for track in selected]
            async with db._number_reward_lock:
                if ctx.mm.partner(uid) != partner or ctx.mm.partner(partner) != uid:
                    await ctx.ack("Диалог завершён", alert=True)
                    return
                ts = int(time.time())
                cur = await db.db.execute(
                    """INSERT OR IGNORE INTO battle_games
                       (user_a,user_b,inviter_id,game_type,total_questions,question_ids,created_at,updated_at)
                       VALUES (?,?,?,'music',?,?,?,?)""",
                    (uid, partner, uid, ROUNDS, json.dumps(selected, ensure_ascii=False), ts, ts),
                )
                await db.db.commit()
            if not cur.rowcount:
                await ctx.ack("У вас уже есть игра", alert=True)
                return
            gid = int(cur.lastrowid)
            await ctx.ack()
            try:
                await ctx.bot.send_message(
                    partner, f"🎵 <b>Собеседник приглашает сыграть!</b>\n\nКатегория: <b>{html.escape(category_label)}</b>\n\n" + ANSWER_RULES,
                    parse_mode="HTML",
                    reply_markup=markup(
                        [("Играть", f"game:music:yes:{gid}"), ("Не сейчас", f"game:music:no:{gid}")],
                    ),
                )
            except Exception:
                await db.cancel_battle(gid)
                await ctx.reply("Не удалось отправить приглашение.")
                return
            await ctx.reply(f"🎵 <b>Приглашение отправлено</b>\n\nКатегория: <b>{html.escape(category_label)}</b>\n\n" + ANSWER_RULES, markup(
                [("Отменить", f"game:music:stop:{gid}")],
            ))
            return
        try:
            gid = int(parts[3])
            rnd = int(parts[4]) if len(parts) > 4 else -1
            stage = int(parts[5]) if len(parts) > 5 else -1
        except (IndexError, ValueError):
            await ctx.ack("Игра не найдена", alert=True)
            return
        row = await db.get_battle(gid)
        if row is None or row["game_type"] != "music" or uid not in pair(row) or not current(ctx, row):
            await ctx.ack("Игра уже закончилась", alert=True)
            return
        status = row["status"]
        if action in ("stop", "no"):
            if status not in ("invited", "active", "round_done") or (
                    action == "no" and (status != "invited" or uid == row["inviter_id"])):
                await ctx.ack("Игра уже закончилась")
                return
            await db.cancel_battle(gid)
            await ctx.ack()
            await notify(ctx, row, "🎵 Игра завершена.", K.chat_keyboard())
            return
        if action == "yes" and status == "invited" and uid != row["inviter_id"]:
            sql, params = ("UPDATE battle_games SET status='active',answer_a=0,answer_b=0,music_wrong_a=0,music_wrong_b=0,music_guesses_a='[]',music_guesses_b='[]',music_winner_id=0,music_round_reward=0,updated_at=? WHERE id=? AND status='invited'",
                           (int(time.time()), gid))
        elif action == "next" and status == "round_done" and rnd == row["question_index"]:
            sql, params = ("UPDATE battle_games SET status='active',question_index=question_index+1,answer_a=0,answer_b=0,music_wrong_a=0,music_wrong_b=0,music_guesses_a='[]',music_guesses_b='[]',music_winner_id=0,music_round_reward=0,updated_at=? WHERE id=? AND status='round_done' AND question_index=?",
                           (int(time.time()), gid, rnd))
        elif action == "skip":
            result, _ = await vote_next(ctx, uid, gid, rnd, stage)
            await ctx.ack({"advanced": "Следующий отрывок · −1 попытка", "resolved": "Песня пропущена", "waiting": "Ждём подтверждения собеседника"}.get(result, "Кнопка уже неактуальна"))
            return
        else:
            await ctx.ack("Кнопка уже неактуальна")
            return
        async with db._number_reward_lock:
            cur = await db.db.execute(sql, params)
            await db.db.commit()
            fresh = await db.get_battle(gid) if cur.rowcount else None
        await ctx.ack()
        if fresh is not None:
            await send_clip(ctx, fresh)
