"""TARJIMA: /tarjima buyrug'i.
  - botning xabari ustiga javob (reply) qilib /tarjima yozing, o'sha xabar tarjima qilinadi;
  - faqat /tarjima yozsangiz, botning oxirgi xabari tarjima qilinadi;
  - /tarjima <matn> yozsangiz, shu matn tarjima qilinadi.
Inglizcha matn o'zbekchaga, o'zbekcha matn inglizchaga o'giriladi.
Qiyin so'zlar 'so'z = ma'nosi' ko'rinishida alohida qatorlarda beriladi.
Bot shaxsiyati ishlatilmaydi: tarjima neytral va aniq bo'ladi.
"""
import asyncio
from google.genai import types
from ai import gen, SAFETY
from config import CHAT_MODELS
from database import get_history

PROMPT = (
    "Matnni tarjima qil. Matn inglizcha bo'lsa, o'zbekchaga (lotin "
    "yozuvida, tabiiy, og'zaki uslubda), matn o'zbekcha bo'lsa, "
    "inglizchaga tarjima qil. Format: birinchi qatorda faqat tarjima. "
    "Keyin, agar bor bo'lsa, 2-4 ta muhim yoki qiyin so'z/ibora, har "
    "biri alohida qatorda 'so'z = ma'nosi' ko'rinishida (inglizcha "
    "so'zlarning ma'nosi o'zbekcha). Kirish, salom yoki qo'shimcha "
    "izoh yozma.\n\nMatn:\n"
)


async def tarjima_cmd(update, ctx):
    msg = update.message
    cid = msg.chat_id
    src = " ".join(ctx.args).strip() if ctx.args else ""
    if not src and msg.reply_to_message:
        r_ = msg.reply_to_message
        src = (r_.text or r_.caption or "").strip()
    if not src:
        try:
            hist = await asyncio.to_thread(get_history, cid)
        except Exception as e:
            print("TARJIMA tarix xato:", repr(e))
            hist = []
        for h in reversed(hist):
            if h.get("role") == "model" and (h.get("content") or "").strip():
                src = h["content"].strip()
                break
    if not src:
        await msg.reply_text(
            "Tarjima qilinadigan gap topilmadi. Botning xabari ustiga "
            "javob qilib /tarjima yozing yoki /tarjima <matn> deb yozing.")
        return
    try:
        await ctx.bot.send_chat_action(cid, "typing")
    except Exception:
        pass
    try:
        r = await gen(
            models=CHAT_MODELS, contents=PROMPT + src[:1500],
            config=types.GenerateContentConfig(
                temperature=0.3, safety_settings=SAFETY))
        text = (r.text or "").strip()
    except Exception as e:
        print("TARJIMA xato:", repr(e))
        text = ""
    await msg.reply_text(
        text or "Tarjima qilib bo'lmadi, birozdan keyin qayta urinib ko'ring.")
