"""GEMINI: mijoz, xavfsizlik sozlamalari va gen().

gen() vazifalari:
- Yuklamani Gemini modellari orasida teng taqsimlash (round-robin). Gemma modellari aylantirilmaydi:
  ro'yxat oxirida bo'lsa zaxira, boshida bo'lsa (yengil vazifalar) birinchi bo'ladi.
- Gemma ga JSON rejimi va xavfsizlik sozlamalari yuborilmaydi (qo'llab-quvvatlanmasligi mumkin);
  system instruction rad etilsa, u birinchi xabarga qo'shib yuboriladi.
- Gemma xato bersa vaqtincha o'tkazib yuboriladi (429/503: 1 daqiqa, timeout: 2 daqiqa, boshqa xato: 30 daqiqa).
- Gemma 503 (band) bersa qayta urinilmaydi; Gemma kutish vaqti 20 s, Gemini 30 s (env AI_TIMEOUT).
- Bir vaqtda ko'pi bilan MAX_CONC ta so'rov (guruh + lichka + relay to'qnashmasin).
- Har so'rovga vaqt chegarasi (TIMEOUT soniya): osilib qolmaydi.
- 503/500 bo'lsa bir marta qisqa kutib qayta urinish, keyin keyingi model.
- 429 (limit) bo'lsa darhol keyingi model.
- 400 INVALID_ARGUMENT (oxirgi xabar model rolida) bo'lsa bitta "davom eting" qo'shib qayta urinish.
"""
import asyncio, os, itertools, re, time
from google import genai
from google.genai import types
from config import FALLBACKS

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

SAFETY = [
    types.SafetySetting(category=c, threshold="BLOCK_NONE")
    for c in ("HARM_CATEGORY_HARASSMENT",
              "HARM_CATEGORY_HATE_SPEECH",
              "HARM_CATEGORY_SEXUALLY_EXPLICIT",
              "HARM_CATEGORY_DANGEROUS_CONTENT")]

MAX_CONC = 2        # bir vaqtda ko'pi bilan shuncha so'rov
TIMEOUT = int(os.environ.get("AI_TIMEOUT", "30"))   # bitta so'rov uchun soniya (Gemini)
GEMMA_TIMEOUT = 20  # Gemma uchun qisqaroq: band bo'lsa tez keyingi modelga o'tamiz
RETRY_WAIT = 5      # 503 dan keyin kutish
_SEM = asyncio.Semaphore(MAX_CONC)
_RR = itertools.count()


def _code(s, *codes):
    """Xato matnida HTTP kod alohida son sifatida bormi ('500' ni '15000' ichidan topmaydi)."""
    return any(re.search(r"(?<!\d)%d(?!\d)" % c, s) for c in codes)


_COOL = {}   # model -> qaysi vaqtgacha o'tkazib yuboriladi (faqat Gemma)


def _is_gemma(m):
    return str(m).lower().startswith("gemma")


def _order(models):
    """Gemini'larni aylantirib yuklamani taqsimlaydi; Gemma'lar o'z o'rnida (boshida yoki oxirida)."""
    models = list(dict.fromkeys(models))      # takrorlar olib tashlanadi (CHAT_MODEL=gemma bo'lsa ham)
    now = time.time()
    ms = [m for m in models if _COOL.get(m, 0) <= now] or models
    g = [m for m in ms if _is_gemma(m)]
    o = [m for m in ms if not _is_gemma(m)]
    if len(o) > 1:
        s = next(_RR) % len(o)
        o = o[s:] + o[:s]
    return g + o if models and _is_gemma(models[0]) else o + g


_JSON_HINT = "\n\nMUHIM: javobni faqat bitta JSON obyekt sifatida qaytar (``` belgilarsiz)."


def _gemma_kw(kw, fold=False):
    """Gemma uchun so'rovni moslaydi: JSON rejimi va safety olib tashlanadi, kerak bo'lsa system matni xabarga qo'shiladi."""
    kw = dict(kw)
    cfg = kw.get("config")
    if cfg is None:
        return kw
    want_json = getattr(cfg, "response_mime_type", None) == "application/json"
    si = getattr(cfg, "system_instruction", None)
    upd = {"response_mime_type": None, "safety_settings": None}
    if isinstance(si, str) and want_json:
        upd["system_instruction"] = si + _JSON_HINT
        si = upd["system_instruction"]
    if fold and isinstance(si, str):
        upd["system_instruction"] = None
        c = kw.get("contents")
        head = types.Content(role="user", parts=[types.Part(text="[Ko'rsatma]\n" + si)])
        if isinstance(c, list):
            kw["contents"] = [head] + list(c)
        elif isinstance(c, str):
            kw["contents"] = [head, types.Content(role="user", parts=[types.Part(text=c)])]
    try:
        kw["config"] = cfg.model_copy(update=upd)
    except Exception:
        pass
    return kw


def _fix_tail(kw):
    """Oxirgi xabar model rolida bo'lsa, 'davom eting' qo'shadi. Qo'shilsa True."""
    c = kw.get("contents")
    if not isinstance(c, list) or not c:
        return False
    last = c[-1]
    if getattr(last, "role", None) != "model":
        return False
    kw["contents"] = list(c) + [types.Content(
        role="user", parts=[types.Part(text="(Davom eting.)")])]
    return True


def _tmo(model):
    return GEMMA_TIMEOUT if _is_gemma(model) else TIMEOUT


async def _call(model, kw, tmo=None):
    async with _SEM:
        return await asyncio.wait_for(
            client.aio.models.generate_content(model=model, **kw),
            timeout=tmo or _tmo(model))


async def gen(models=None, **kw):
    kw.pop("model", None)
    tmo = kw.pop("timeout", None)   # ixtiyoriy: shu so'rov uchun vaqt chegarasi (soniya)
    last = None
    for model in _order(models or FALLBACKS):
        gem = _is_gemma(model)
        fold = False
        for attempt in range(2):
            try:
                t0 = time.time()
                resp = await _call(model, _gemma_kw(kw, fold) if gem else kw, tmo)
                if (resp.text or "").strip():
                    print("MODEL OK:", model, str(round(time.time() - t0, 1)) + "s")
                    return resp
                fr = None
                try:
                    fr = resp.candidates[0].finish_reason
                except Exception:
                    pass
                print("BLOK/BO'SH:", model, fr,
                      getattr(resp, "prompt_feedback", None))
                last = RuntimeError("BLOK: bo'sh javob")
                break
            except asyncio.TimeoutError:
                last = RuntimeError("Gemini javob bermadi (vaqt tugadi)")
                print("VAQT TUGADI:", model)
                if gem:
                    _COOL[model] = time.time() + 120
                break
            except Exception as e:
                last = e
                s_ = str(e)
                if _code(s_, 429) or "RESOURCE_EXHAUSTED" in s_:
                    print("LIMIT, keyingi model:", model, s_[:80])
                    if gem:
                        _COOL[model] = time.time() + 60
                    break
                if gem and (_code(s_, 503, 500) or "UNAVAILABLE" in s_):
                    print("GEMMA band (503), keyingi model:", model, s_[:60])
                    _COOL[model] = time.time() + 60
                    break
                if (_code(s_, 503, 500) or "UNAVAILABLE" in s_):
                    print("QAYTA URINISH:", model, s_[:80])
                    if attempt == 0:
                        await asyncio.sleep(RETRY_WAIT)
                        continue
                    break
                bad = _code(s_, 400) or "INVALID_ARGUMENT" in s_
                if gem and bad and not fold and any(
                        w in s_.lower() for w in ("instruction", "developer", "system")):
                    fold = True
                    print("GEMMA: system instruction xabarga qo'shildi:", model)
                    continue
                if bad and attempt == 0 and _fix_tail(kw):
                    print("400: oxiriga 'davom eting' qo'shildi:", model)
                    continue
                print("MODEL xato, keyingisi:", model, s_[:80])
                if gem:
                    _COOL[model] = time.time() + 1800
                break
    raise last or RuntimeError("Gemini: hech qanday model ishlamadi")
