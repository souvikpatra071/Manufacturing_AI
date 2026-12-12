import base64
import hashlib
import io
import os
import re
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from gtts import gTTS
from gtts.lang import tts_langs
from langdetect import DetectorFactory, detect_langs

from sales_Agent import Sales_agent

load_dotenv(override=True)
DetectorFactory.seed = 0

BASE = Path(__file__).parent
LOGO_NAMES = ("INDORAMA.jpg", "INDORAMA.png", "indorama_logo.png",
              "indorama_logo.jpg", "indorama_logo.jpeg")
LOGO = next((BASE / n for n in LOGO_NAMES if (BASE / n).exists()), None)

st.set_page_config(
    page_title="Indorama Sales Analysis",
    page_icon=str(LOGO) if LOGO else "📊",
    layout="wide",
)

# -----------------------------
# Languages (global)
# -----------------------------
# Name -> ISO code. Used for translation (any name works) and for voice (gTTS supports a subset).
LANGUAGES = {
    "Afrikaans": "af", "Albanian": "sq", "Amharic": "am", "Arabic": "ar", "Armenian": "hy",
    "Assamese": "as", "Azerbaijani": "az", "Basque": "eu", "Belarusian": "be", "Bengali": "bn",
    "Bosnian": "bs", "Bulgarian": "bg", "Burmese": "my", "Catalan": "ca", "Chinese": "zh-CN",
    "Croatian": "hr", "Czech": "cs", "Danish": "da", "Dhivehi": "dv", "Dutch": "nl",
    "English": "en", "Esperanto": "eo", "Estonian": "et", "Filipino": "fil", "Finnish": "fi",
    "French": "fr", "Galician": "gl", "Georgian": "ka", "German": "de", "Greek": "el",
    "Gujarati": "gu", "Haitian Creole": "ht", "Hausa": "ha", "Hebrew": "he", "Hindi": "hi",
    "Hungarian": "hu", "Icelandic": "is", "Indonesian": "id", "Irish": "ga", "Italian": "it",
    "Japanese": "ja", "Javanese": "jw", "Kannada": "kn", "Kazakh": "kk", "Khmer": "km",
    "Kinyarwanda": "rw", "Korean": "ko", "Kurdish": "ku", "Kyrgyz": "ky", "Lao": "lo",
    "Latvian": "lv", "Lithuanian": "lt", "Luxembourgish": "lb", "Macedonian": "mk",
    "Malagasy": "mg", "Malay": "ms", "Malayalam": "ml", "Maltese": "mt", "Marathi": "mr",
    "Mongolian": "mn", "Nepali": "ne", "Norwegian": "no", "Odia": "or", "Pashto": "ps",
    "Persian": "fa", "Polish": "pl", "Portuguese": "pt", "Punjabi": "pa", "Romanian": "ro",
    "Russian": "ru", "Serbian": "sr", "Sindhi": "sd", "Sinhala": "si", "Slovak": "sk",
    "Slovenian": "sl", "Somali": "so", "Spanish": "es", "Swahili": "sw", "Swedish": "sv",
    "Tajik": "tg", "Tamil": "ta", "Telugu": "te", "Thai": "th", "Tigrinya": "ti",
    "Turkish": "tr", "Turkmen": "tk", "Ukrainian": "uk", "Urdu": "ur", "Uzbek": "uz",
    "Vietnamese": "vi", "Welsh": "cy", "Xhosa": "xh", "Yoruba": "yo", "Zulu": "zu",
}
CODE_TO_NAME = {v.lower(): k for k, v in LANGUAGES.items()}
CODE_TO_NAME.update({"zh-tw": "Chinese", "tl": "Filipino"})  # extra codes langdetect may return

# Common misspellings / alternate names -> canonical name
ALIASES = {
    "portugese": "Portuguese", "portugues": "Portuguese", "bangla": "Bengali",
    "mandarin": "Chinese", "cantonese": "Chinese", "farsi": "Persian", "tagalog": "Filipino",
    "burmese": "Burmese", "myanmar": "Burmese", "castilian": "Spanish", "oriya": "Odia",
    "panjabi": "Punjabi", "pilipino": "Filipino", "bahasa": "Indonesian",
}

# Country selected in the sidebar -> language of the reply.
# Every language here must exist in LANGUAGES above.
_COUNTRIES = {
    "Afghanistan": "Pashto", "Albania": "Albanian", "Algeria": "Arabic", "Andorra": "Catalan",
    "Angola": "Portuguese", "Argentina": "Spanish", "Armenia": "Armenian", "Australia": "English",
    "Austria": "German", "Azerbaijan": "Azerbaijani", "Bahrain": "Arabic", "Bangladesh": "Bengali",
    "Belarus": "Belarusian", "Belgium": "Dutch", "Benin": "French", "Bhutan": "English",
    "Bolivia": "Spanish", "Bosnia and Herzegovina": "Bosnian", "Botswana": "English",
    "Brazil": "Portuguese", "Brunei": "Malay", "Bulgaria": "Bulgarian", "Burkina Faso": "French",
    "Burundi": "French", "Cambodia": "Khmer", "Cameroon": "French", "Canada": "English",
    "Chad": "French", "Chile": "Spanish", "China": "Chinese", "Colombia": "Spanish",
    "Congo (DRC)": "French", "Costa Rica": "Spanish", "Croatia": "Croatian", "Cuba": "Spanish",
    "Cyprus": "Greek", "Czech Republic": "Czech", "Denmark": "Danish",
    "Dominican Republic": "Spanish", "Ecuador": "Spanish", "Egypt": "Arabic",
    "El Salvador": "Spanish", "Estonia": "Estonian", "Ethiopia": "Amharic", "Finland": "Finnish",
    "France": "French", "Georgia": "Georgian", "Germany": "German", "Ghana": "English",
    "Greece": "Greek", "Guatemala": "Spanish", "Haiti": "Haitian Creole", "Honduras": "Spanish",
    "Hong Kong": "Chinese", "Hungary": "Hungarian", "Iceland": "Icelandic", "India": "Hindi",
    "Indonesia": "Indonesian", "Iran": "Persian", "Iraq": "Arabic", "Ireland": "English",
    "Israel": "Hebrew", "Italy": "Italian", "Ivory Coast": "French", "Jamaica": "English",
    "Japan": "Japanese", "Jordan": "Arabic", "Kazakhstan": "Kazakh", "Kenya": "Swahili",
    "Kuwait": "Arabic", "Kyrgyzstan": "Kyrgyz", "Laos": "Lao", "Latvia": "Latvian",
    "Lebanon": "Arabic", "Libya": "Arabic", "Lithuania": "Lithuanian", "Luxembourg": "Luxembourgish",
    "Madagascar": "Malagasy", "Malaysia": "Malay", "Maldives": "Dhivehi", "Mali": "French",
    "Malta": "Maltese", "Mexico": "Spanish", "Mongolia": "Mongolian", "Morocco": "Arabic",
    "Mozambique": "Portuguese", "Myanmar": "Burmese", "Nepal": "Nepali", "Netherlands": "Dutch",
    "New Zealand": "English", "Nicaragua": "Spanish", "Niger": "French", "Nigeria": "English",
    "North Macedonia": "Macedonian", "Norway": "Norwegian", "Oman": "Arabic", "Pakistan": "Urdu",
    "Panama": "Spanish", "Paraguay": "Spanish", "Peru": "Spanish", "Philippines": "Filipino",
    "Poland": "Polish", "Portugal": "Portuguese", "Qatar": "Arabic", "Romania": "Romanian",
    "Russia": "Russian", "Rwanda": "Kinyarwanda", "Saudi Arabia": "Arabic", "Senegal": "French",
    "Serbia": "Serbian", "Singapore": "English", "Slovakia": "Slovak", "Slovenia": "Slovenian",
    "Somalia": "Somali", "South Africa": "English", "South Korea": "Korean", "Spain": "Spanish",
    "Sri Lanka": "Sinhala", "Sudan": "Arabic", "Sweden": "Swedish", "Switzerland": "German",
    "Syria": "Arabic", "Taiwan": "Chinese", "Tajikistan": "Tajik", "Tanzania": "Swahili",
    "Thailand": "Thai", "Tunisia": "Arabic", "Turkey": "Turkish", "Turkmenistan": "Turkmen",
    "UAE": "Arabic", "Uganda": "English", "UK": "English", "Ukraine": "Ukrainian",
    "Uruguay": "Spanish", "USA": "English", "Uzbekistan": "Uzbek", "Venezuela": "Spanish",
    "Vietnam": "Vietnamese", "Yemen": "Arabic", "Zambia": "English", "Zimbabwe": "English",
}
COUNTRY_LANG = {"Match the language I ask in": None, **dict(sorted(_COUNTRIES.items()))}

SUGGESTIONS = [
    "Which entity had the highest sales in October 2026?",
    "Show total sales by entity for 2025",
    "What is the latest invoice date for each entity?",
    "Compare 2024 and 2025 sales by entity",
]


def pick_language(question: str, country: str):
    """1) country selected in the dropdown, 2) language named in the question,
    3) language of the question."""
    forced = COUNTRY_LANG.get(country)
    if forced:  # a country is selected -> always use its language
        return forced, LANGUAGES[forced]

    # Auto mode ("Match the language I ask in")
    names = sorted(list(LANGUAGES) + list(ALIASES), key=len, reverse=True)
    m = re.search(
        r"\b(?:answer|reply|respond|explain|tell|say|speak|give)\b.*?\bin\s+("
        + "|".join(re.escape(n) for n in names) + r")\b", question, re.I)
    if m:
        word = m.group(1).lower()
        name = ALIASES.get(word) or next(k for k in LANGUAGES if k.lower() == word)
    else:
        name = "English"
        try:
            best = detect_langs(question)[0]
            if best.prob >= 0.85:
                name = CODE_TO_NAME.get(best.lang.lower(), "English")
        except Exception:
            pass
    return name, LANGUAGES[name]


# -----------------------------
# Look and feel
# -----------------------------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap');
:root{--ink:#0F2742;--steel:#5B6B7C;--mist:#F3F5F7;--line:#D9DFE6;--amber:#E8A317;}

html, body, .stApp, [data-testid="stSidebar"]{
  font-family:'IBM Plex Sans','Segoe UI',Roboto,Helvetica,Arial,sans-serif;}
.stApp{background:var(--mist);}
header[data-testid="stHeader"]{background:transparent;}
#MainMenu, footer, [data-testid="stAppDeployButton"], .stDeployButton{display:none !important;}
.block-container{max-width:980px;padding-top:1.4rem;padding-bottom:6rem;}

/* header band */
.hero{display:flex;align-items:center;gap:22px;background:var(--ink);
  border-bottom:4px solid var(--amber);border-radius:8px;padding:22px 28px;margin-bottom:22px;}
.hero-logo{background:#fff;padding:10px 16px;border-radius:4px;display:flex;align-items:center;}
.hero-logo img{height:48px;width:auto;display:block;}
.hero-text h1{color:#fff;font-size:1.75rem;font-weight:600;letter-spacing:-0.01em;
  line-height:1.2;margin:0;padding:0;}
.hero-text p{color:#C9D3DF;margin:.4rem 0 0;font-size:.98rem;max-width:58ch;}

/* conversation: questions are compact bubbles, answers are open report panels */
[data-testid="stChatMessage"]{background:transparent;border:none;box-shadow:none;padding:.25rem 0;}
[data-testid^="stChatMessageAvatar"]{display:none;}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){justify-content:flex-end;}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{
  flex:0 1 auto;width:fit-content;max-width:78%;margin-left:auto;background:var(--ink);
  border-radius:14px 14px 2px 14px;padding:.7rem 1.1rem;}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) p{color:#fff;margin:0;}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"]{
  background:#fff;border-left:4px solid var(--amber);border-radius:2px 10px 10px 2px;
  padding:1rem 1.3rem;box-shadow:0 1px 2px rgba(15,39,66,.10);}
.lang-note{color:var(--steel);font-size:.82rem;}

/* suggestion rows and buttons */
.try-heading{color:var(--steel);font-weight:500;margin:.2rem 0 .6rem;}
.stButton>button{width:100%;justify-content:flex-start;text-align:left;background:#fff;
  border:1px solid var(--line);border-radius:6px;color:var(--ink);padding:.7rem 1rem;font-weight:500;}
.stButton>button p{text-align:left;}
.stButton>button:hover{border-color:var(--ink);background:#fff;color:var(--ink);}
.stButton>button:focus-visible{outline:2px solid var(--amber);outline-offset:2px;}

/* panels */
[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line);}
[data-testid="stExpander"]{background:#fff;border:1px solid var(--line);border-radius:6px;}
[data-testid="stChatInput"]{border-radius:8px;border:1px solid var(--line);}
[data-testid="stChatInput"]:focus-within{border-color:var(--ink);}

@media (max-width:640px){
  .hero{flex-direction:column;align-items:flex-start;padding:18px;}
  .hero-text h1{font-size:1.4rem;}
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{max-width:92%;}
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_data
def logo_img_tag() -> str:
    if not LOGO:
        return ""
    mime = "image/png" if LOGO.suffix.lower() == ".png" else "image/jpeg"
    b64 = base64.b64encode(LOGO.read_bytes()).decode()
    return f'<img src="data:{mime};base64,{b64}" alt="Indorama">'


if LOGO:
    try:
        st.logo(str(LOGO), size="large")
    except TypeError:
        st.logo(str(LOGO))

logo_html = f'<div class="hero-logo">{logo_img_tag()}</div>' if LOGO else ""
st.markdown(
    f'<div class="hero">{logo_html}<div class="hero-text">'
    "<h1>Sales analysis assistant</h1>"
    "<p>Ask about sales in plain language, by typing or speaking. "
    "Answers come straight from the Fabric warehouse.</p></div></div>",
    unsafe_allow_html=True,
)


# -----------------------------
# Voice helpers
# -----------------------------
@st.cache_resource
def get_groq():
    return Groq()  # reads GROQ_API_KEY from the environment


@st.cache_data
def voice_languages() -> set:
    return set(tts_langs())


def voice_code(code: str):
    """Return the gTTS code for a language, or None if voice is not supported."""
    supported = voice_languages()
    for c in (code, {"he": "iw", "fil": "tl"}.get(code)):
        if c and c in supported:
            return c
    return None


def transcribe(audio_bytes: bytes) -> str:
    """Speech to text with Groq Whisper (language auto-detected)."""
    result = get_groq().audio.transcriptions.create(
        file=("question.wav", audio_bytes),
        model="whisper-large-v3-turbo",
        response_format="text",
    )
    return (result if isinstance(result, str) else result.text).strip()


def speak(text: str, lang_code: str) -> bytes:
    """Text to speech with gTTS. Returns MP3 bytes."""
    clean = re.sub(r"[*_`#>|]", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()[:1500]
    buf = io.BytesIO()
    gTTS(clean, lang=lang_code).write_to_fp(buf)
    return buf.getvalue()


PREFERRED_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
    "qwen/qwen3-32b",
    "meta-llama/llama-4-scout-17b-16e-instruct",
]


@st.cache_resource
def translate_model() -> str:
    """Pick a chat model your Groq key can use. Set TRANSLATE_MODEL in .env to force one."""
    forced = os.getenv("TRANSLATE_MODEL")
    if forced:
        return forced
    try:
        ids = [m.id for m in get_groq().models.list().data]
    except Exception:
        return PREFERRED_MODELS[0]
    for p in PREFERRED_MODELS:
        if p in ids:
            return p
    chat = [i for i in ids if not re.search(r"whisper|guard|tts|playai|orpheus", i, re.I)]
    return chat[0] if chat else PREFERRED_MODELS[0]


def translate(text: str, language: str) -> str:
    """Translate text into the chosen language with Groq (independent of Translator_agent)."""
    resp = get_groq().chat.completions.create(
        model=translate_model(),
        temperature=0,
        messages=[
            {"role": "system", "content": (
                f"You are a professional translator. Translate the user's text into {language}. "
                f"The whole output must be written in {language}, whatever language the input is in. "
                "Keep numbers, dates, entity codes, currency symbols and markdown formatting unchanged. "
                "Output only the translation, with no notes or explanations."
            )},
            {"role": "user", "content": text},
        ],
    )
    return resp.choices[0].message.content.strip()


def already_in(text: str, lang_code: str) -> bool:
    try:
        best = detect_langs(text)[0]
        return best.prob >= 0.9 and best.lang.lower().split("-")[0] == lang_code.lower().split("-")[0]
    except Exception:
        return False


def answer_question(question: str, language: str, lang_code: str):
    result = Sales_agent.run_sync(question + "\n\n(Write your answer in English.)")
    english_answer = result.output
    if already_in(english_answer, lang_code):
        final_answer = english_answer
    else:
        final_answer = translate(english_answer, language)
        if not already_in(final_answer, lang_code):  # wrong language came back: retry once, strictly
            final_answer = translate(
                english_answer,
                f"{language} (IMPORTANT: write ONLY in {language} and its normal script; "
                "do NOT use Bengali or any other language)",
            )
    return final_answer, english_answer


def render_assistant(content: str, lang: str = "English", english: str = ""):
    st.markdown(content)
    if lang and lang.lower() != "english":
        st.markdown(f'<span class="lang-note">Answered in {lang}</span>', unsafe_allow_html=True)
        if english:
            with st.expander("Show the English version"):
                st.write(english)


# -----------------------------
# Sidebar
# -----------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.subheader("Settings")
    st.caption(f"App version: v3 | Translation model: {translate_model()}")
    country = st.selectbox(
        "Country",
        list(COUNTRY_LANG),
        help="The reply will always be in this country's language. "
             "Choose 'Match the language I ask in' to let the question decide, "
             "for example 'answer in German'.",
    )
    speak_answers = st.toggle("Read answers aloud", value=True)
    if st.button("Clear conversation"):
        st.session_state.messages = []
        st.rerun()
    with st.expander("What can I ask?"):
        st.write(
            "Ask about sales by entity, month, year or invoice date. "
            "Name the entity code and the period to get the most precise answer."
        )

# -----------------------------
# Inputs
# -----------------------------
with st.expander("Ask by voice", expanded=True):
    audio = st.audio_input("Record your question, then press stop")

welcome = st.empty()

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "assistant":
            render_assistant(m["content"], m.get("lang", "English"), m.get("english", ""))
        else:
            st.markdown(m["content"])

pending = st.session_state.pop("pending", None)
typed = st.chat_input("Ask about sales, for example: which entity sold the most in October 2026?")
question = pending or typed

if not question and audio is not None:
    data = audio.getvalue()
    digest = hashlib.md5(data).hexdigest()
    if digest != st.session_state.get("last_audio"):  # don't re-process on reruns
        st.session_state.last_audio = digest
        try:
            with st.spinner("Transcribing your question..."):
                question = transcribe(data)
        except Exception as e:
            st.error(f"The recording could not be transcribed: {e}. Record it again or type the question.")

# first visit: show example questions
if not question and not st.session_state.messages:
    with welcome.container():
        st.markdown('<div class="try-heading">Try asking</div>', unsafe_allow_html=True)
        for i, s in enumerate(SUGGESTIONS):
            if st.button(s, key=f"sugg_{i}"):
                st.session_state.pending = s
                st.rerun()

# -----------------------------
# Answer
# -----------------------------
if question:
    welcome.empty()
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    language, lang_code = pick_language(question, country)
    st.caption(f"Country: {country}  |  Reply language: {language}")

    with st.chat_message("assistant"):
        try:
            with st.spinner("Reading the sales data..."):
                final_answer, english_answer = answer_question(question, language, lang_code)

            render_assistant(final_answer, language, english_answer)
            st.session_state.messages.append({
                "role": "assistant", "content": final_answer,
                "lang": language, "english": english_answer,
            })

            if speak_answers:
                tts_code = voice_code(lang_code)
                if tts_code:
                    try:
                        with st.spinner("Preparing the voice reply..."):
                            mp3 = speak(final_answer, tts_code)
                        st.audio(mp3, format="audio/mp3", autoplay=True)
                    except Exception as e:
                        st.warning(f"The voice reply failed, but the written answer is above. ({e})")
                else:
                    st.caption(f"Voice replies are not available in {language}. The answer is text only.")
        except Exception as e:
            st.error(
                "The sales data could not be read for this question. "
                "Check that the Fabric connection is working, then ask again."
            )
            with st.expander("Technical details"):
                st.exception(e)