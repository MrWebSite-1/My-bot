"""TIL: xabar tilini (ingliz / o'zbek) aniqlaydi va modelga qat'iy til
eslatmasini tayyorlaydi. Tashqi kutubxona kerak emas.
"""
import re

_EN = set("""the a an is are was were be been am i you he she it we they me my
your his her our their to of in on at for with from by and but or not no yes
do does did done have has had will would can could should what how why when
where who whom which this that these those there here just so very really
about like want need think know feel felt today yesterday tomorrow tonight
now going go went gone get got make made say said see saw come came take
took give gave love hate work worked day time life home friend friends
people thing things something nothing everything anything if then than
because as up down out all some any more much many one two also still again
well maybe sure sorry thanks thank please good great nice fine cool tired
happy sad bad morning night evening hello hi hey bye okay
i'm i've i'll i'd you're you've you'll we're they're it's that's what's
there's here's let's don't doesn't didn't can't won't isn't aren't wasn't
couldn't wouldn't shouldn't haven't hasn't who's
""".split())

_UZ = set("""men sen siz u biz bu shu va bilan uchun nima qanday qachon qayerda
nega yo'q yoq ha bor emas edi ekan lekin yana juda hozir bugun kecha ertaga
yaxshi mayli rahmat salom qalay bo'ldi kerak mumkin menga senga sizga ham
endi keyin avval qilib qildim bo'lsa deb degan nimaga qaysi qalaysiz
assalomu alaykum gap ish uy oshna bormi nimadir hech kim kimdir
""".split())

_NOTE_EN = ("[Language note: the user's message is in English. Write "
            "'answer' and 'speech' ONLY in English, whatever language the "
            "earlier messages were in. No Uzbek words in the reply, except when "
            "the user asks for a translation or the Uzbek meaning of "
            "something: then give that Uzbek translation too.]")
_NOTE_UZ = ("[Til eslatmasi: foydalanuvchi xabari o'zbekcha. 'answer' va "
            "'speech'ni O'ZBEKCHA yoz, oldingi xabarlar inglizcha bo'lsa ham "
            "(tarjima yoki inglizcha so'z/gap so'ralgan bo'lsa, o'sha "
            "so'z/gap inglizcha qoladi).]")


def _words(text):
    t = (text or "").lower()
    for ch in "’ʻʼ`":
        t = t.replace(ch, "'")
    return re.findall(r"[a-z']+", t)


def lang_of(text):
    """'en', 'uz' yoki None (noaniq)."""
    ws = _words(text)
    if not ws:
        return None
    en = uz = 0
    for w in ws:
        w = w.strip("'")
        if w in _EN:
            en += 1
        elif w in _UZ or re.search(r"[og]'", w):
            uz += 2 if re.search(r"[og]'", w) else 1
    if en > uz:
        return "en"
    if uz > en:
        return "uz"
    return None


def is_english(text):
    return lang_of(text) == "en"


def lang_note(text, history=None):
    """Hozirgi matn uchun modelga qo'shiladigan til eslatmasi.
    Matn yo'q (ovoz, stiker, rasm) bo'lsa None: o'shanda model qoidaga ko'ra hal qiladi.
    Til noaniq bo'lsa foydalanuvchining oldingi xabari tiliga qaraydi, u ham
    noaniq bo'lsa o'zbekcha."""
    if not (text or "").strip():
        return None
    lang = lang_of(text)
    if lang is None:
        for h in reversed(history or []):
            if h.get("role") == "user":
                lang = lang_of(h.get("content"))
                if lang:
                    break
    return _NOTE_EN if lang == "en" else _NOTE_UZ
