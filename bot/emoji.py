"""
Premium-emoji formatter.

We never send plain unicode emojis. Every visible glyph is replaced by a
Telegram premium custom_emoji entity (MessageEntity type='custom_emoji'),
using ONLY the IDs explicitly provided by the project owner.

Usage:
    text, entities = pe("{fire} Hello {rocket} world")
    await message.answer(text, entities=entities)

You can also reference any raw glyph from ALL_CUSTOM_EMOJIS with the same
syntax by passing the glyph itself, e.g. pe("{👤} profile"). The mapping
prefers explicit named tokens from EMOJI for stability.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from aiogram.types import MessageEntity


# --- Named tokens (primary, stable API) ---------------------------------------
EMOJI: Dict[str, Tuple[str, str]] = {
    "fire":        ("\U0001F525",   "5985588873223213323"),  # 🔥
    "lightning":   ("\u26A1\uFE0F", "5987649967899020821"),  # ⚡️
    "diamond":     ("\U0001F48E",   "5987688163043184496"),  # 💎
    "warning":     ("\u26A0\uFE0F", "5987780040983580019"),  # ⚠️
    "green":       ("\u2705",       "5987621191618138109"),  # ✅
    "red":         ("\u274C",       "5987553846530936831"),  # ❌
    "rocket":      ("\U0001F680",   "5985582469426975309"),  # 🚀
    "note":        ("\U0001F4DD",   "5987736485720231709"),  # 📝
    "star":        ("\u2B50\uFE0F", "5987699982793182983"),  # ⭐️
    "doc":         ("\U0001F4C4",   "5987635334945444280"),  # 📄
    "pin":         ("\U0001F4CC",   "5987801167927709489"),  # 📌
    "double_exc":  ("\u203C\uFE0F", "5987780040983580019"),  # ‼️
    "cpu":         ("\U0001F5A5",   "5987681492958974134"),  # 🖥
    "ram":         ("\U0001F4BE",   "5987688163043184496"),  # 💾
    "disk":        ("\U0001F4BF",   "5987792582288086421"),  # 💿
    "net":         ("\U0001F310",   "5985674072489464681"),  # 🌐
    "clock":       ("\U0001F550",   "5987996734968565666"),  # 🕐
    "host":        ("\U0001F50C",   "5988038228647612587"),  # 🔌
    "person":      ("\U0001F464",   "5985500761969135884"),  # 👤
    "crown":       ("\U0001F451",   "5987784812692247561"),  # 👑
    "shield":      ("\U0001F6E1",   "5987574410834349782"),  # 🛡
    "premium":     ("\U0001F4A0",   "5985588873223213323"),  # 💠
    "folder":      ("\U0001F4C1",   "5987564463690092300"),  # 📁
    "trash":       ("\U0001F5D1",   "5987881011369742250"),  # 🗑
    "plus":        ("\u2795",       "5987847360300977754"),  # ➕
    "signal":      ("\U0001F4F6",   "5988043107730460727"),  # 📶
    "players":     ("\U0001F465",   "5987598080399118774"),  # 👥
    "key":         ("\U0001F511",   "5987574410834349782"),  # 🔑
    "lock":        ("\U0001F512",   "5985555183499743416"),  # 🔒
    "chart":       ("\U0001F4C8",   "5987989339034882306"),  # 📈
    "refresh":     ("\U0001F504",   "5987538341698998883"),  # 🔄
    "check":       ("\u2611\uFE0F", "5987872485859659330"),  # ☑️
    "traffic":     ("\U0001F9F1",   "5987725052517290172"),  # 🧱
    "back":        ("\u2B05\uFE0F", "5325598171018051937"),  # ⬅️
    "server_pick": ("\U0001F4C2",   "5985823550236266218"),  # 📂
}


# --- Extra raw glyph -> custom_emoji_id pairs ---------------------------------
# Every line: "<emoji> <id>". When several IDs exist for the same glyph we keep
# the first as default (later entries are kept for completeness).
_RAW_LIST = """
🖼 5987725052517290172
👤 5985500761969135884
⭐️ 5987813554613391737
📂 5987543280911388745
📂 5985426652308443842
❌ 5988018531927594162
❌ 5987899784671792422
❌ 5985441083398558607
❌ 5987964380979924937
❌ 5987673796377579208
⚽️ 5987981470654796080
🐻 5987590319393214676
📝 5987736485720231709
🪙 5985568905920254414
⚡️ 5987649967899020821
📖 5987727238655643497
🤖 5987936442217664306
💼 5987761718653096026
👨‍🎨 5987992019094474958
🗓 5988026374537875771
🤙 5987573234013310373
📸 5985533188972220512
👩‍🎨 5987813915390643753
📣 5988015508270615551
✅ 5987621191618138109
❌ 5987553846530936831
⛓ 5987574410834349782
🖼 5987545308135952698
📄 5987635334945444280
© 5987954798907887573
👥 5985335113670464151
🗑 5987881011369742250
✍️ 5987647811825438351
↔️ 5985496814894190805
🎭 5987794802786176466
📁 5987564463690092300
📂 5985823550236266218
➡️ 5985688855766897273
🎮 5987661083274385846
🎓 5987764085180075742
❤️ 5987756590462144582
🏘 5987784812692247561
🚪 5988038228647612587
💡 5987980744805323036
📍 5988062671306493814
🔒 5985555183499743416
💬 5987856091969491239
💬 5987857397639548776
🌘 5987606829247499962
🎵 5987633101562449747
🔕 5987907644461945690
👤 5987865893084861885
🎶 5987665146313444958
↗️ 5988043107730460727
👤 5987709766728683841
📌 5987801167927709489
✈️ 5985582469426975309
➕ 5987847360300977754
🍑 5985424479054991301
🔫 5987973065403797894
👏 5987604806317903465
🔄 5987538341698998883
⭐️ 5987668273049637083
🌠 5985588873223213323
🔃 5985813929509524032
⬅️ 5985567187933336066
❗️ 5987780040983580019
🔄 5987737258814344491
🤚 5987642799598604969
🗳 5987986435636990825
⬇️ 5987571936933187621
🕔 5987996734968565666
⏲ 5988096704627347922
👀 5985412663599960164
✅ 5987872485859659330
✅ 5987727474878845809
⬆️ 5987996077838570294
⬆️ 5988042888687128479
🖼 5987722389637566286
🔼 5987619864473243542
💻 5987681492958974134
ℹ️ 5988080534075477912
➡️ 5987558145793200151
🙂 5987765060137652112
🔇 5985616970899263721
🔊 5985333047791193867
📈 5987989339034882306
❌ 5985482766056166283
☀️ 5987894411667705876
✈️ 5987541674593619687
📚 5987936747160342935
👥 5987598080399118774
📦 5987792582288086421
✋ 5987972408273801494
📹 5987608195047100422
📞 5985546378816786759
📼 5987958561299239188
⬅️ 5985515644030816734
🙃 5987964084627181654
🔫 5985636293957128220
🎙 5985564817111389033
💰 5987688163043184496
⚙ 5987950396566408701
⭐️ 5987699982793182983
💬 5987888166785257636
➕ 5987832546958773662
♾ 5987685581767839738
💬 5988068748685217607
💬 5987940771544698809
➡️ 5985674072489464681
👤 5987557724886405444
👤 5985460737168904071
📸 5987925825058509225
📸 5988094067517427413
""".strip()


def _build_glyph_map() -> Dict[str, str]:
    out: Dict[str, str] = {}
    # Primary mapping from named tokens
    for _, (glyph, eid) in EMOJI.items():
        out.setdefault(glyph, eid)
    # Extend from raw list (do not overwrite)
    for line in _RAW_LIST.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.rsplit(" ", 1)
        if len(parts) != 2:
            continue
        glyph, eid = parts[0].strip(), parts[1].strip()
        out.setdefault(glyph, eid)
    return out


GLYPH_TO_ID: Dict[str, str] = _build_glyph_map()


# --- Token regex --------------------------------------------------------------
_TOKEN_RE = re.compile(r"\{([^{}]+)\}")


@dataclass
class Formatted:
    text: str
    entities: List[MessageEntity]


def _utf16_len(s: str) -> int:
    """Telegram measures entity offsets/lengths in UTF-16 code units."""
    return len(s.encode("utf-16-le")) // 2


def pe(template: str) -> Tuple[str, List[MessageEntity]]:
    """
    Render a template like "{fire} Hello {rocket} world".

    Tokens supported:
      - named:  {fire}, {rocket}, ...                       (keys of EMOJI)
      - glyph:  {👤}, {⚡️}, ...                            (any glyph from GLYPH_TO_ID)

    Returns the final text (with raw unicode glyphs as visible placeholders for
    non-Premium clients) and the list of MessageEntity custom_emoji entries
    pointing at the original premium IDs only.
    """
    out_parts: List[str] = []
    entities: List[MessageEntity] = []
    cursor16 = 0
    last = 0
    for m in _TOKEN_RE.finditer(template):
        # Append plain segment before the token
        plain = template[last:m.start()]
        if plain:
            out_parts.append(plain)
            cursor16 += _utf16_len(plain)

        token = m.group(1).strip()
        glyph: str | None
        eid: str | None

        if token in EMOJI:
            glyph, eid = EMOJI[token]
        elif token in GLYPH_TO_ID:
            glyph, eid = token, GLYPH_TO_ID[token]
        else:
            # Unknown token -> render literally without entity (no fallback emoji)
            literal = m.group(0)
            out_parts.append(literal)
            cursor16 += _utf16_len(literal)
            last = m.end()
            continue

        out_parts.append(glyph)
        glyph_len16 = _utf16_len(glyph)
        entities.append(
            MessageEntity(
                type="custom_emoji",
                offset=cursor16,
                length=glyph_len16,
                custom_emoji_id=eid,
            )
        )
        cursor16 += glyph_len16
        last = m.end()

    tail = template[last:]
    if tail:
        out_parts.append(tail)

    return "".join(out_parts), entities


def pe_button(token: str, label: str) -> str:
    """
    For inline keyboard buttons we cannot use entities, so we emit the raw
    unicode glyph for the named token. This is the only place in the project
    where a non-premium glyph reaches the user (Telegram limitation).
    """
    if token in EMOJI:
        return f"{EMOJI[token][0]} {label}"
    return label
