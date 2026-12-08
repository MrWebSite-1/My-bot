"""CHUQUR SUHBAT REJIMI: /chuqur on|off (faqat shaxsiy chatda).

Nima qiladi:
  - o'zi haqidagi jiddiy suhbat uchun alohida ko'rsatma (character.DEEP_RULE),
    uzunroq, o'ylangan javoblar, faqat kuchli model (DEEP_MODEL yoki CHAT_MODEL);
  - zaxira modelga (flash-lite, Gemma) TUSHMAYDI: limit tugasa, shuni aytadi;
  - xavfli gap (o'ziga zarar, o'lim istagi) aniqlansa, modelsiz, tayyor
    xavfsizlik javobi beriladi (crisis_text);
  - suhbat xotiraga, faktlarga, xulosaga TUSHMAYDI: tarix faqat RAMda
    (oxirgi 8 juft xabar, 3 soat), bot qayta ishga tushsa tozalanadi;
  - kuniga DEEP_DAILY ta javob (standart 20), Gemini limiti tez tugamasin.

Baza: Supabase SQL Editor'da bir marta:

    alter table settings add column if not exists deep_mode boolean default false;
"""
import asyncio
import re
import time
from collections import deque
from datetime import datetime

from google.genai import types

from ai import gen, SAFETY
from character import BASE, DEEP_RULE
from config import TZ, DEEP_MODELS, DEEP_DAILY, DEEP_TIMEOUT, CRISIS_LINE
from database import get_settings, update_setting, list_facts
from utils import order_facts

SQL = ("alter table settings add column if not exists "
       "deep_mode boolean default false;")

SESSION_SEC = 3 * 3600      # shuncha jim turilsa, suhbat tarixi tozalanadi
REMIND_EVERY = 8            # har 8-javobda "men mutaxassis emasman" eslatmasi
HIST = {}                   # cid -> {"t": vaqt, "msgs": deque, "n": javoblar}
DAY = {}                    # cid -> (sana, soni)

_APOS = str.maketrans({"ʻ": "'", "ʼ": "'", "’": "'", "‘": "'",
                       "`": "'", "´": "'"})
CRISIS = re.compile("|".join([
    # o'zbekcha (lotin)
    r"o'lgim kel(?!may)", r"o'lib ketgim kel(?!may)", r"o'lmoqchiman",
    r"o'lishni (?:xohlayman|istayman)", r"o'zimni o'ldir", r"o'zimga zarar",
    r"o'zimni kes", r"o'zimni osib", r"o'zimni yaralay",
    r"yashagim kelmay", r"yashashni (?:xohlamayman|istamayman)",
    r"yashashdan charchadim", r"hayotdan to'ydim", r"hayotimni tugat",
    r"jonimga qasd", r"suitsid", r"suicid", r"o'lsam yaxshi",
    r"yo'q bo'lib ketsam", r"yashashning ma'nosi yo'q",
    # ruscha
    r"хочу умереть", r"не хочу жить", r"покончить с собой",
    r"убить себя", r"суицид", r"наложить на себя руки",
    # inglizcha
    r"kill myself", r"(?<!n't )(?<!not )want to die", r"wanna die",
    r"end my life", r"don'?t want to live", r"hurt myself",
    r"self[- ]?harm", r"better off dead",
]), re.I)


def is_crisis(text):
    return bool(CRISIS.search((text or "").translate(_APOS)))


def crisis_text():
    t = ("Yozganingiz meni jiddiy tashvishga soldi, siz men uchun muhimsiz. 💛\n\n"
         "Hozir yolg'iz qolmang: ishongan bir odamingizga (oila a'zosi yoki "
         "do'stingiz) hoziroq yozing yoki qo'ng'iroq qiling, yoningizga chaqiring.\n\n"
         "O'zingizga zarar yetkazish xavfi bo'lsa yoki o'zingizni xavfsiz his "
         "qilmasangiz, zudlik bilan favqulodda xizmatga qo'ng'iroq qiling.")
    if CRISIS_LINE:
        t += "\n\n" + CRISIS_LINE
    t += ("\n\nMen shu yerdaman, lekin hozir sizga jonli inson yordami kerak. "
          "Agar adashgan bo'lsam va gap boshqa narsa haqida bo'lsa, shunchaki ayting.")
    return t


def _sess(cid):
    s = HIST.get(cid)
    if s and time.time() - s["t"] > SESSION_SEC:
        s = None
    if not s:
        s = HIST[cid] = {"t": time.time(), "msgs": deque(maxlen=16), "n": 0}
    return s


def _push(cid, user_text, answer):
    s = _sess(cid)
    s["t"] = time.time()
    s["msgs"].append(("user", user_text))
    s["msgs"].append(("model", answer))


def _take(cid):
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    d, n = DAY.get(cid, (today, 0))
    if d != today:
        n = 0
    if n >= DEEP_DAILY:
        return False
    DAY[cid] = (today, n + 1)
    return True


def _refund(cid):
    d, n = DAY.get(cid, ("", 0))
    if n > 0:
        DAY[cid] = (d, n - 1)


async def deep_cmd(update, ctx):
    msg = update.message
    cid = msg.chat_id
    if msg.chat.type != "private":
        await msg.reply_text("Chuqur suhbat faqat shaxsiy chatda ishlaydi.")
        return
    arg = (ctx.args[0].lower() if ctx.args else "")
    st = await asyncio.to_thread(get_settings, cid)
    cur = st.get("deep_mode") is True
    if arg in ("on", "bor", "1"):
        new = True
    elif arg in ("off", "yoq", "yo'q", "0"):
        new = False
    else:
        await msg.reply_text(
            "Chuqur suhbat hozir: %s\n"
            "Ichki holatingiz haqida o'ylangan, uzunroq suhbat. Men psixolog "
            "emasman, tashxis qo'ymayman.\n/chuqur on - yoqish\n/chuqur off - o'chirish"
            % ("yoqilgan" if cur else "o'chirilgan"))
        return
    if new and not DEEP_MODELS:
        await msg.reply_text(
            "Chuqur suhbat uchun model belgilanmagan. Render'da DEEP_MODEL "
            "(yoki CHAT_MODEL) o'zgaruvchisini kuchliroq Flash modeliga qo'ying.")
        return
    try:
        await asyncio.to_thread(update_setting, cid, "deep_mode", new)
    except Exception as e:
        print("DEEP_MODE xato:", repr(e))
        await msg.reply_text(
            "Sozlamani saqlab bo'lmadi: bazada deep_mode ustuni yo'q. "
            "Supabase SQL Editor'da shuni ishga tushiring:\n" + SQL)
        return
    if new:
        await msg.reply_text(
            "Chuqur suhbat yoqildi 🌙\n\n"
            "• Men psixolog emasman: tashxis qo'ymayman, \"ehtimol\" deb "
            "fikr aytaman, noto'g'ri bo'lsam to'g'rilang.\n"
            "• Bu suhbat xotiraga saqlanmaydi (faqat vaqtincha, 3 soat), bot "
            "qayta ishga tushsa tozalanadi.\n"
            "• Juda shaxsiy ma'lumot (ism, manzil, hujjat) yozmang.\n"
            "• Kuniga %d tagacha javob.\n\n"
            "/chuqur off - oddiy rejimga qaytish" % DEEP_DAILY)
    else:
        HIST.pop(cid, None)
        await msg.reply_text("Chuqur suhbat o'chirildi, vaqtincha tarix tozalandi.")


async def deep_turn(update, ctx, st):
    """Chuqur rejimdagi bitta matnli xabarga javob (chat.py _handle_core chaqiradi)."""
    msg = update.message
    cid = msg.chat_id
    text = (msg.text or "").strip()
    if not text:
        return
    if is_crisis(text):          # xavfsizlik doim va modelsiz, limitga bog'liq emas
        ans = crisis_text()
        await msg.reply_text(ans)
        _push(cid, text, ans)
        return
    if not DEEP_MODELS:
        await msg.reply_text("Chuqur suhbat modeli belgilanmagan. /chuqur off "
                             "bilan oddiy rejimga qayting.")
        return
    if not _take(cid):
        await msg.reply_text(
            "Bugungi chuqur suhbat limiti tugadi (kuniga %d ta javob). Ertaga "
            "davom etamiz. Hozir oddiy gaplashish uchun /chuqur off." % DEEP_DAILY)
        return

    facts = []
    try:
        rows = order_facts(await asyncio.to_thread(list_facts, cid), limit=30)
        facts = [x["fact"] for x in rows]
    except Exception as e:
        print("DEEP faktlar xato:", repr(e))
    now = datetime.now(TZ)
    system = BASE + DEEP_RULE + "\n\nHozir: %s (Toshkent)." % now.strftime("%Y-%m-%d %H:%M")
    if facts:
        system += ("\n\nFoydalanuvchi haqida bilganlaring (faqat mavzuga "
                   "aloqador bo'lsa ishlat, o'zing eslatib o'tirma):\n- "
                   + "\n- ".join(facts))
    s = _sess(cid)
    contents = [types.Content(role=r, parts=[types.Part(text=t)])
                for r, t in s["msgs"]]
    contents.append(types.Content(role="user", parts=[types.Part(text=text)]))
    cfg = types.GenerateContentConfig(
        system_instruction=system, safety_settings=SAFETY)  # Gemini 3.x: temperature berilmaydi
    try:
        r = await gen(models=DEEP_MODELS, contents=contents, config=cfg,
                      timeout=DEEP_TIMEOUT)
        answer = (r.text or "").strip()
    except Exception as e:
        print("DEEP xato:", repr(e))
        answer = ""
    if not answer:
        _refund(cid)
        await msg.reply_text(
            "Hozir kuchli model band yoki limit tugagan, sifatsiz javob "
            "bermaslik uchun to'xtadim. Birozdan keyin yozing yoki /chuqur off "
            "bilan oddiy rejimga qayting.")
        return
    s["n"] += 1
    if s["n"] % REMIND_EVERY == 0:
        answer += ("\n\n(Eslatma: men psixolog emasman. Og'ir bo'lsa, yaqin "
                   "odamingiz yoki mutaxassis bilan ham gaplashing.)")
    for i in range(0, len(answer), 3800):
        await msg.reply_text(answer[i:i + 3800])
    _push(cid, text, answer)
