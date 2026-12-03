"""TUZATISH REJIMI: /tuzat on|off (yoki /fix on|off).
Inglizcha xatolarni tuzatishni yoqadi/o'chiradi. Sozlama settings
jadvalidagi fix_mode ustunida saqlanadi. Supabase SQL Editor'da bir marta:

    alter table settings add column if not exists fix_mode boolean default true;

Ustun bo'lmasa yoki qiymat bo'sh bo'lsa, rejim YONIQ hisoblanadi.
"""
import asyncio
from database import get_settings, update_setting

SQL = ("alter table settings add column if not exists "
       "fix_mode boolean default true;")


async def fix_cmd(update, ctx):
    cid = update.message.chat_id
    arg = (ctx.args[0].lower() if ctx.args else "")
    st = await asyncio.to_thread(get_settings, cid)
    cur = st.get("fix_mode") is not False
    if arg in ("on", "bor", "1"):
        new = True
    elif arg in ("off", "yoq", "yo'q", "0"):
        new = False
    else:
        await update.message.reply_text(
            "Tuzatish rejimi hozir: %s\n"
            "Inglizcha yozganingizda xatolaringizni qisqa ✏️ bilan "
            "ko'rsataman.\n/tuzat on - yoqish\n/tuzat off - o'chirish"
            % ("yoqilgan" if cur else "o'chirilgan"))
        return
    try:
        await asyncio.to_thread(update_setting, cid, "fix_mode", new)
    except Exception as e:
        print("FIX_MODE xato:", repr(e))
        await update.message.reply_text(
            "Sozlamani saqlab bo'lmadi: bazada fix_mode ustuni yo'q. "
            "Supabase SQL Editor'da shuni ishga tushiring:\n" + SQL)
        return
    await update.message.reply_text(
        "Tuzatish rejimi yoqildi ✏️" if new else "Tuzatish rejimi o'chirildi.")
