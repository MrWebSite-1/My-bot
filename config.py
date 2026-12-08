"""SOZLAMALAR: raqamlar, ro'yxatlar, uslublar, ovozlar, jadval, ruxsat.
Oddiy o'zgartirishlar (soat, uslub nomi, ovoz ro'yxati) shu yerda.
"""
import os, re
from datetime import timezone, timedelta
from telegram.ext import filters

VOICE = "uz-UZ-MadinaNeural"

TZ = timezone(timedelta(hours=5))

UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"

HISTORY = 16

EXTRACT_EVERY = 5

SUMMARY_EVERY = 30

KEEP_DAYS = 30

REPEATS = {"daily": "har kuni", "weekly": "har hafta",
           "weekdays": "ish kunlari"}

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]")

STYLES = {
    "muloyim": ("🌸 Muloyim", ""),
    "quvnoq": ("😄 Quvnoq",
        "Hozirgi uslub: quvnoq, energiyali va o'ynoqi; emojini "
        "biroz ko'proq ishlat (lekin har gapda emas), ba'zan "
        "hazil qil, lekin g'amxo'rlikni yo'qotma."),
    "sokin": ("🌙 Sokin",
        "Hozirgi uslub: sokin, yumshoq va o'ychan; gaplar qisqa "
        "va mayin bo'lsin."),
    "hazilkash": ("😏 Hazilkash",
        "Hozirgi uslub: hazilkash, shirin qochirimlar va yengil "
        "hazillar bilan; hazil bilan, lekin fikringni aytishdan qochma."),
    "ishchan": ("📋 Ishchan",
        "Hozirgi uslub: aniq, tartibli va lo'nda; ortiqcha gap va "
        "emojisiz, foydali javobga e'tibor ber."),
}

VOICES = {"uz-UZ-MadinaNeural": "Madina (ayol)",
          "uz-UZ-SardorNeural": "Sardor (erkak)"}

RATES = {"-20%": "🐢 Sekin", "+0%": "Oddiy", "+20%": "🐇 Tez"}

VMODES = {"auto": "Ovozga ovoz bilan", "always": "Doim ovozli",
          "off": "Ovozsiz"}

ENGINES = {"edge": "Oddiy (Edge)", "gemini": "Insoniy (Gemini)"}

GVOICES = {"Sulafat": "Sulafat (iliq)",
           "Achernar": "Achernar (yumshoq)",
           "Vindemiatrix": "Vindemiatrix (mayin)",
           "Aoede": "Aoede (yengil)"}

GTTS_MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]

TTS_STYLE = {
    "muloyim": "Speak in Uzbek as a young, soft-spoken woman. "
               "Warm and gentle, with a faint smile in the voice. "
               "Calm, unhurried pace, natural short pauses, soft "
               "intonation. Never robotic or like a news announcer.",
    "quvnoq": "Speak in Uzbek as a cheerful young woman, lively "
              "but still warm and sweet.",
    "sokin": "Speak in Uzbek, very softly and slowly, almost "
             "whispering, soothing like a quiet bedtime talk.",
    "hazilkash": "Speak in Uzbek, playful and affectionate, with "
                 "light teasing in the voice.",
    "ishchan": "Speak in Uzbek, clear, calm and friendly.",
}

STATE = {}

PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "")

IMAGES_ON = True
# Stiker tanlash: asosiy (birinchi) paketdan ehtimoli (qolgani boshqa paketlardan)
STICKER_PRIMARY_P = 0.5

SLOTS = [("ertalab", 9), ("tushlik", 13), ("kechqurun", 21)]

# Uzoq jimlikdan keyin botning o'zi yozishi
JIMLIK_HOURS = 8
# Siz javob bermasangiz (bot ketma-ket 2 ta yozgan): shuncha soatdan keyin
# BIR marta qo'shimcha eslatadi, keyin siz yozguncha jim turadi. 0 = o'chiq.
UNANSWERED_RETRY_H = 24
JIMLIK_START = 10
JIMLIK_END = 22

ALLOWED = {int(x) for x in
           os.environ.get("ALLOWED_IDS", "").split(",")
           if x.strip()}

ACCESS = (filters.User(user_id=list(ALLOWED))
          if ALLOWED else filters.ALL)

# Guruhlar: faqat shu chat ID'lardagina ishlaydi (manfiy raqamlar, vergul bilan).
# Bo'sh bo'lsa yoki ALLOWED_IDS bo'sh bo'lsa, bot hech bir guruhda ishlamaydi.
ALLOWED_CHATS = ({int(x) for x in
                  os.environ.get("ALLOWED_CHATS", "").split(",")
                  if x.strip()} if ALLOWED else set())

# Guruhda murojaat uchun qo'shimcha nomlar (vergul bilan). Asosiy ism
# character.py dagi NAME'dan olinadi.
BOT_NAMES = [x.strip().lower() for x in
             os.environ.get("BOT_NAMES", "").split(",") if x.strip()]

# Qaysi chatlarda ishlash: shaxsiy chat har doim, guruh faqat ro'yxatdagi.
# Kanal xabarlari va tahrirlangan xabarlar o'tmaydi.
_PRIV = filters.ChatType.PRIVATE
if ALLOWED_CHATS:
    _PRIV = _PRIV | (filters.ChatType.GROUPS &
                     filters.Chat(chat_id=list(ALLOWED_CHATS)))
CHAT_OK = filters.UpdateType.MESSAGE & _PRIV

FALLBACKS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]

# Gemma 4 (Gemini API ichida, limiti katta). Faqat ZAXIRA va yengil vazifalar uchun.
# O'chirish: GEMMA_MODEL=off
_gm = os.environ.get("GEMMA_MODEL", "gemma-4-31b-it").strip()
GEMMA = [] if _gm.lower() in ("", "off", "0", "yoq") else [_gm]

SAFE_MODELS = FALLBACKS + GEMMA
LIGHT_MODELS = GEMMA + FALLBACKS

_cm = os.environ.get("CHAT_MODEL", "").strip()

CHAT_MODELS = ([_cm] if _cm else []) + SAFE_MODELS

# Bot-bot va sizsiz gaplashuv uchun (ixtiyoriy yengilroq model: PEER_MODEL env)
_pm = os.environ.get("PEER_MODEL", "").strip()
PEER_MODELS = ([_pm] if _pm else []) + SAFE_MODELS

# Botning o'zi yozish rejasi: kuniga necha marta, qaysi soatlar oralig'ida,
# ikki xabar orasida kamida necha daqiqa
PROACTIVE_HOURS = (8, 23)
PROACTIVE_PER_DAY = (3, 5)
PROACTIVE_GAP = 75
# Server o'chiq bo'lsa, kechikkan salom shuncha daqiqagacha hali yuboriladi
SLOT_LATE_MAX_MIN = 240

# B variant: ikki bot orasida xabar uzatish (relay)
# PEER_URL: ikkinchi botning Render manzili (masalan https://my-bot2-xxxx.onrender.com)
# RELAY_SECRET: ikkala botda bir xil yashirin kalit
# PEER_NAME: ikkinchi botning ismi (guruhda unga murojaatni tanish uchun)
PEER_URL = os.environ.get("PEER_URL", "").strip().rstrip("/")
RELAY_SECRET = os.environ.get("RELAY_SECRET", "").strip()
PEER_NAME = os.environ.get("PEER_NAME", "").strip()

ANIM_SECRET = os.environ.get("ANIM_SECRET", "").strip()
ANIM_ORIGIN = os.environ.get("ANIM_ORIGIN", "").strip().rstrip("/")


# ---- Chuqur suhbat rejimi (chuqur.py) ----
# DEEP_MODEL (vergul bilan bir nechta bo'lishi mumkin, masalan: gemini-3.8-flash,gemini-3.7-flash)
# bo'lmasa CHAT_MODEL ishlatiladi; ikkalasi ham bo'lmasa rejim yoqilmaydi.
# Zaxira (flash-lite, Gemma) ATAYIN ishlatilmaydi: sifat tushmasin.
_dm = (os.environ.get("DEEP_MODEL", "").strip()
       or os.environ.get("CHAT_MODEL", "").strip())
DEEP_MODELS = [m.strip() for m in _dm.split(",") if m.strip()]   # vergul bilan bir nechta: navbat bo'yicha
try:
    DEEP_DAILY = max(1, int(os.environ.get("DEEP_DAILY", "20")))
except ValueError:
    DEEP_DAILY = 20
# Chuqur rejimda model uzoqroq "o'ylaydi": bitta so'rov uchun kutish (soniya).
try:
    DEEP_TIMEOUT = max(30, int(os.environ.get("DEEP_TIMEOUT", "90")))
except ValueError:
    DEEP_TIMEOUT = 90
# Favqulodda yordam matni (ixtiyoriy), masalan "Favqulodda xizmat: 112". O'zingiz tekshirib yozing.
CRISIS_LINE = os.environ.get("CRISIS_LINE", "").strip()
