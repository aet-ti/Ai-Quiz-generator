"""
🪐 QuizCraft Cosmos — AI Quiz Generator (Streamlit + Groq, free models)

Run locally:   streamlit run app.py
Secrets:       the Groq key is read ONLY from Streamlit secrets / environment
               variables — it never appears in this code. See README.md.
"""

import html
import io
import json
import math
import os
import random
import threading
import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from groq import Groq

# ══════════════════════════════════════════════════════════════
# Config
# ══════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="QuizCraft Cosmos",
    page_icon="🪐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Models on Groq's FREE plan (Dec 2026). Limits ≈ 30 req/min, 1,000 req/day, 8K tokens/min.
MODELS = {
    "🌌 GPT-OSS 120B · best quality": "openai/gpt-oss-120b",
    "⚡ GPT-OSS 20B · fastest": "openai/gpt-oss-20b",
    "🌏 Qwen 3.8 27B · multilingual": "qwen/qwen3.8-27b",
}
MAX_SOURCE_CHARS = 6000  # keeps each request inside the free tokens/min limit
LANGUAGES = ["English", "Urdu", "Hindi", "Arabic", "Spanish", "French", "German", "Chinese"]
TIMERS = {"Off": 0, "15 sec": 15, "30 sec": 30, "45 sec": 45, "60 sec": 60}
BASE_XP = {"Easy": 80, "Medium": 100, "Hard": 130}
NAV = ["🚀 Mission", "🃏 Flashcards", "🏆 Leaderboard", "📜 My Records"]
RECORD_COLUMNS = [
    "Date", "Time", "Name", "Class", "Subject", "Topic", "Difficulty",
    "Questions", "Correct", "Percentage", "Grade", "XP", "Model",
]
QUICK_TOPICS = [
    "🧬 DNA & Genetics", "🌍 Climate Change", "🐍 Python Basics",
    "🏛️ Mughal Empire", "⚛️ Atoms & Molecules", "🧮 Algebra",
]

ss = st.session_state
esc = html.escape


# ══════════════════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════════════════
def secret(key, default=None):
    """Read a value from Streamlit secrets, then environment. Never hard-coded."""
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.environ.get(key, default)


def md(block: str):
    """Render HTML safely through st.markdown (strip indentation & blank lines,
    otherwise Markdown turns indented HTML into code blocks)."""
    clean = "\n".join(line.strip() for line in block.splitlines() if line.strip())
    st.markdown(clean, unsafe_allow_html=True)


def now_local():
    try:
        return datetime.now(ZoneInfo(str(secret("TIMEZONE", "Asia/Karachi"))))
    except Exception:
        return datetime.now()


def grade_for(pct):
    for cut, g in [(90, "A+"), (80, "A"), (70, "B"), (60, "C"), (50, "D")]:
        if pct >= cut:
            return g
    return "F"


def rank_for(pct):
    if pct >= 90:
        return "🌌", "Galactic Genius"
    if pct >= 75:
        return "🪐", "Star Commander"
    if pct >= 60:
        return "🚀", "Rocket Ranger"
    if pct >= 40:
        return "☄️", "Rising Comet"
    return "🛰️", "Space Cadet"


def initials(name):
    parts = [p for p in name.split() if p]
    return "".join(p[0] for p in parts[:2]).upper() or "?"


# ══════════════════════════════════════════════════════════════
# Styling — Cosmic Galaxy theme
# ══════════════════════════════════════════════════════════════
def _star_field(n, seed, size=2000):
    rng = random.Random(seed)
    return ", ".join(
        f"{rng.randint(0, size)}px {rng.randint(0, size)}px rgba(255,255,255,{rng.uniform(.35, 1):.2f})"
        for _ in range(n)
    )


@st.cache_data
def build_css():
    s1, s2, s3 = _star_field(520, 1), _star_field(160, 2), _star_field(55, 3)
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700;900&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root {{
  --glass: rgba(22,18,52,.55); --glass-strong: rgba(30,24,70,.82);
  --line: rgba(167,139,250,.24); --violet:#a78bfa; --pink:#f472b6; --cyan:#22d3ee;
  --gold:#fbbf24; --green:#34d399; --red:#fb7185; --text:#ece9ff; --muted:#a5a1c9;
}}
html, body, .stApp, .stMarkdown, p, label, input, textarea, button, li {{ font-family:'Space Grotesk',sans-serif; }}
.stApp {{
  background:
    radial-gradient(ellipse 60% 50% at 12% 8%, rgba(124,58,237,.38), transparent 60%),
    radial-gradient(ellipse 45% 40% at 88% 18%, rgba(236,72,153,.22), transparent 60%),
    radial-gradient(ellipse 55% 45% at 72% 92%, rgba(34,211,238,.16), transparent 60%),
    radial-gradient(ellipse 40% 35% at 6% 88%, rgba(99,102,241,.25), transparent 60%),
    #05040f;
  background-attachment: fixed; color: var(--text);
}}
[data-testid="stAppViewContainer"] {{ background: transparent; position: relative; z-index: 0; }}
[data-testid="stHeader"] {{ background: transparent; }}
#MainMenu, footer, [data-testid="stDecoration"] {{ visibility: hidden; }}
[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, rgba(20,14,48,.96), rgba(8,6,24,.97));
  border-right: 1px solid var(--line);
}}
.block-container {{ padding-top: 2.2rem; max-width: 1150px; }}

/* ---------- Animated universe ---------- */
.cosmos {{ position: fixed; inset: 0; z-index: -1; pointer-events: none; overflow: hidden; }}
.stars {{ position: absolute; top: 0; left: 0; border-radius: 50%; background: transparent; }}
.stars::after {{ content:""; position:absolute; top:2000px; left:0; border-radius:50%; }}
.s1, .s1::after {{ width:1px; height:1px; box-shadow:{s1}; }}
.s2, .s2::after {{ width:2px; height:2px; box-shadow:{s2}; }}
.s3, .s3::after {{ width:3px; height:3px; box-shadow:{s3}; }}
.s1 {{ animation: drift 220s linear infinite; }}
.s2 {{ animation: drift 140s linear infinite, twinkle 5s ease-in-out infinite alternate; }}
.s3 {{ animation: drift 90s linear infinite, twinkle 3s ease-in-out infinite alternate; }}
@keyframes drift {{ from {{ transform: translateY(0); }} to {{ transform: translateY(-2000px); }} }}
@keyframes twinkle {{ from {{ opacity: .45; }} to {{ opacity: 1; }} }}
.shoot {{ position:absolute; width:160px; height:2px; border-radius:999px; opacity:0;
  background: linear-gradient(90deg, #fff, rgba(167,139,250,.6), transparent);
  filter: drop-shadow(0 0 6px #fff); animation: shoot 11s ease-in infinite; }}
.shoot.a {{ top:10%; left:78%; animation-delay: 1s; }}
.shoot.b {{ top:32%; left:98%; animation-delay: 5s; }}
.shoot.c {{ top:4%;  left:50%; animation-delay: 8.5s; }}
@keyframes shoot {{
  0% {{ opacity:0; transform: rotate(-32deg) translateX(0); }}
  2% {{ opacity:1; }}
  10% {{ opacity:0; transform: rotate(-32deg) translateX(-700px); }}
  100% {{ opacity:0; transform: rotate(-32deg) translateX(-700px); }}
}}
.planet {{ position:absolute; right:-90px; bottom:-90px; width:330px; height:330px; border-radius:50%; opacity:.6;
  background: radial-gradient(circle at 32% 30%, #ddd6fe 0%, #8b5cf6 30%, #4c1d95 62%, #1e0b3d 85%);
  box-shadow: 0 0 90px rgba(139,92,246,.55), inset -40px -40px 70px rgba(0,0,0,.65);
  animation: float 14s ease-in-out infinite; }}
.planet::before {{ content:""; position:absolute; left:50%; top:50%; width:175%; height:36%; border-radius:50%;
  border: 3px solid rgba(251,191,36,.38); border-top-color: rgba(251,191,36,.08);
  transform: translate(-50%,-50%) rotate(-18deg); box-shadow: 0 0 25px rgba(251,191,36,.25); }}
.moon {{ position:absolute; left:4%; top:16%; width:70px; height:70px; border-radius:50%; opacity:.55;
  background: radial-gradient(circle at 35% 30%, #cffafe, #22d3ee 45%, #164e63 85%);
  box-shadow: 0 0 40px rgba(34,211,238,.5); animation: float 10s ease-in-out infinite reverse; }}
@keyframes float {{ 0%,100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-18px); }} }}
@keyframes shimmer {{ from {{ background-position: 0% 50%; }} to {{ background-position: 300% 50%; }} }}
@keyframes pop {{ 0% {{ transform: scale(.94); opacity:0; }} 100% {{ transform: scale(1); opacity:1; }} }}
@keyframes glowpulse {{ 0%,100% {{ box-shadow: 0 0 22px rgba(52,211,153,.35); }} 50% {{ box-shadow: 0 0 44px rgba(52,211,153,.6); }} }}

/* ---------- Hero ---------- */
.hero {{ text-align:center; padding: .2rem 0 1rem; }}
.hero .kicker {{ font-family:'Orbitron'; letter-spacing:.55em; font-size:.72rem; color: var(--cyan); }}
.hero .title {{ font-family:'Orbitron'; font-weight:900; font-size: clamp(2.1rem, 5.4vw, 3.9rem); line-height:1.05; margin:.35rem 0;
  background: linear-gradient(90deg,#c4b5fd,#f0abfc,#67e8f9,#fde68a,#c4b5fd); background-size:300% 100%;
  -webkit-background-clip:text; background-clip:text; color:transparent; animation: shimmer 10s linear infinite;
  filter: drop-shadow(0 0 22px rgba(167,139,250,.45)); }}
.hero .sub {{ color: var(--muted); font-size:1.05rem; }}

/* ---------- Glass panels (keyed containers) ---------- */
[class*="st-key-panel"] {{
  background: var(--glass); border: 1px solid var(--line) !important; border-radius: 24px !important;
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
  box-shadow: 0 24px 60px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.06); padding: 1.3rem 1.4rem !important;
}}
.glass {{ background: var(--glass); border:1px solid var(--line); border-radius:22px; padding:1.3rem 1.5rem;
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
  box-shadow: 0 24px 60px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.06); animation: pop .35s ease-out; }}
.panel-title {{ font-family:'Orbitron'; font-weight:700; font-size:1rem; letter-spacing:.08em; color:#e9d5ff; margin-bottom:.6rem; }}
.muted {{ color: var(--muted); }}

/* ---------- Buttons ---------- */
.stButton > button, .stDownloadButton > button {{
  width:100%; border-radius:14px; font-weight:600; padding:.62rem 1rem; color: var(--text);
  background: rgba(255,255,255,.045); border:1px solid var(--line); transition: all .2s ease;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
  border-color: var(--violet); color:#fff; transform: translateY(-2px);
  box-shadow: 0 0 0 1px var(--violet), 0 0 26px rgba(167,139,250,.35);
}}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"],
button[data-testid="stBaseButton-primary"] {{
  background: linear-gradient(100deg,#7c3aed,#db2777 50%,#0891b2,#7c3aed); background-size:300% 100%;
  border:none; color:#fff; font-family:'Orbitron'; letter-spacing:.06em; font-weight:700;
  box-shadow: 0 12px 34px rgba(124,58,237,.45); animation: shimmer 8s linear infinite;
}}
.stButton > button:disabled {{ opacity:.45; transform:none; box-shadow:none; }}

/* ---------- Inputs ---------- */
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div, [data-testid="stFileUploaderDropzone"] {{
  background: rgba(10,8,30,.72) !important; border: 1px solid var(--line) !important; border-radius: 14px !important;
}}
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea {{ color: var(--text) !important; background: transparent !important; }}
[data-testid="stWidgetLabel"] p {{ color:#d8d4ff; font-weight:600; }}

/* ---------- Pill radios (nav + source) ---------- */
.st-key-nav div[role="radiogroup"], .st-key-src_mode div[role="radiogroup"] {{
  gap:.35rem; flex-wrap:wrap; justify-content:center; width:fit-content; margin:0 auto .4rem;
  background: var(--glass); border:1px solid var(--line); border-radius:999px; padding:.35rem; backdrop-filter: blur(12px);
}}
.st-key-nav label, .st-key-src_mode label {{ padding:.45rem 1.05rem; border-radius:999px; margin:0 !important; transition: all .2s; cursor:pointer; }}
.st-key-nav label > div:first-child, .st-key-src_mode label > div:first-child {{ display:none; }}
.st-key-nav label:hover, .st-key-src_mode label:hover {{ background: rgba(167,139,250,.14); }}
.st-key-nav label:has(input:checked), .st-key-src_mode label:has(input:checked) {{
  background: linear-gradient(90deg,#7c3aed,#db2777); box-shadow: 0 0 20px rgba(219,39,119,.45);
}}
.st-key-nav label p, .st-key-src_mode label p {{ font-weight:600; color:#fff; }}

/* ---------- Answer option cards ---------- */
[class*="st-key-ans_"] div[role="radiogroup"] {{ gap:.65rem; }}
[class*="st-key-ans_"] div[role="radiogroup"] > label {{
  width:100%; margin:0; padding: 1rem 1.15rem; border-radius:16px; cursor:pointer;
  background: rgba(255,255,255,.035); border:1px solid var(--line); transition: all .18s ease;
}}
[class*="st-key-ans_"] div[role="radiogroup"] > label:hover {{ background: rgba(167,139,250,.13); transform: translateX(5px); }}
[class*="st-key-ans_"] div[role="radiogroup"] > label:has(input:checked) {{
  background: linear-gradient(90deg, rgba(124,58,237,.42), rgba(34,211,238,.16));
  border-color: var(--violet); box-shadow: 0 0 26px rgba(167,139,250,.38);
}}
[class*="st-key-ans_"] label p {{ font-size:1.06rem; color:#fff; }}

/* ---------- HUD ---------- */
.hud {{ display:flex; gap:.7rem; flex-wrap:wrap; }}
.hud-item {{ flex:1; min-width:110px; background: var(--glass); border:1px solid var(--line); border-radius:16px; padding:.65rem .9rem; }}
.hud-label {{ display:block; font-family:'Orbitron'; font-size:.62rem; letter-spacing:.2em; color: var(--muted); }}
.hud-val {{ font-family:'Orbitron'; font-size:1.35rem; font-weight:700; color:#fff; }}
.track {{ position:relative; height:12px; border-radius:999px; background: rgba(255,255,255,.07); margin: 1.1rem 0 1.4rem; border:1px solid var(--line); }}
.track-fill {{ height:100%; border-radius:999px; background: linear-gradient(90deg,#7c3aed,#db2777,#22d3ee); box-shadow: 0 0 16px rgba(219,39,119,.6); transition: width .5s; }}
.rocket {{ position:absolute; top:-15px; font-size:1.5rem; transform: translateX(-50%) rotate(45deg); filter: drop-shadow(0 0 8px #f472b6); transition: left .5s; }}
.timer {{ text-align:center; }}
.timer svg {{ width:92px; height:92px; filter: drop-shadow(0 0 10px rgba(34,211,238,.4)); }}
.timer-label {{ font-family:'Orbitron'; font-size:.6rem; letter-spacing:.25em; color: var(--muted); margin-top:-4px; }}

/* ---------- Question & feedback ---------- */
.q-card {{ background: linear-gradient(145deg, rgba(76,29,149,.55), rgba(17,14,45,.75)); border:1px solid rgba(196,181,253,.3);
  border-radius:24px; padding:1.5rem 1.7rem; margin-bottom:1rem; box-shadow: 0 20px 50px rgba(0,0,0,.4); animation: pop .35s ease-out; }}
.q-title {{ font-size:1.38rem; font-weight:700; line-height:1.45; color:#fff; margin-top:.6rem; }}
.chip {{ display:inline-block; font-size:.74rem; font-weight:600; padding:.25rem .7rem; border-radius:999px; margin-right:.35rem;
  background: rgba(167,139,250,.16); border:1px solid rgba(167,139,250,.35); color:#e9d5ff; }}
.chip.cyan {{ background: rgba(34,211,238,.12); border-color: rgba(34,211,238,.4); color:#a5f3fc; }}
.chip.gold {{ background: rgba(251,191,36,.12); border-color: rgba(251,191,36,.4); color:#fde68a; }}
.feedback {{ border-radius:22px; padding:1.2rem 1.4rem; margin-bottom:1rem; animation: pop .35s ease-out; }}
.feedback.good {{ background: rgba(16,185,129,.12); border:1px solid rgba(52,211,153,.55); animation: pop .35s ease-out, glowpulse 2.4s ease-in-out infinite; }}
.feedback.bad {{ background: rgba(244,63,94,.1); border:1px solid rgba(251,113,133,.5); }}
.feedback.late {{ background: rgba(251,191,36,.1); border:1px solid rgba(251,191,36,.5); }}
.feedback h3 {{ font-family:'Orbitron'; margin:0 0 .3rem; font-size:1.25rem; }}
.opt {{ padding:.75rem 1rem; border-radius:14px; margin:.45rem 0; border:1px solid var(--line); background: rgba(255,255,255,.03); }}
.opt.right {{ border-color: rgba(52,211,153,.7); background: rgba(16,185,129,.16); color:#d1fae5; font-weight:600; }}
.opt.wrong {{ border-color: rgba(251,113,133,.7); background: rgba(244,63,94,.14); color:#ffe4e6; text-decoration: line-through; text-decoration-color: rgba(251,113,133,.6); }}
.explain {{ margin-top:.8rem; padding:.85rem 1rem; border-radius:14px; background: rgba(34,211,238,.07); border-left:3px solid var(--cyan); color:#dbeafe; }}

/* ---------- Results ---------- */
.result-hero {{ display:flex; gap:1.6rem; align-items:center; flex-wrap:wrap; justify-content:center; text-align:left; }}
.rank-title {{ font-family:'Orbitron'; font-size: clamp(1.5rem,3.5vw,2.3rem); font-weight:900;
  background: linear-gradient(90deg,#fde68a,#f0abfc,#67e8f9); -webkit-background-clip:text; background-clip:text; color:transparent; }}
.stats {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(140px,1fr)); gap:.8rem; margin: 1rem 0; }}
.stat {{ background: var(--glass); border:1px solid var(--line); border-radius:18px; padding:1rem; text-align:center; }}
.stat .v {{ font-family:'Orbitron'; font-size:1.6rem; font-weight:700; color:#fff; }}
.stat .l {{ font-size:.78rem; color: var(--muted); letter-spacing:.08em; text-transform:uppercase; }}

/* ---------- Leaderboard ---------- */
.podium {{ text-align:center; border-radius:22px; padding:1.2rem .8rem; border:1px solid var(--line); background: var(--glass); animation: pop .4s ease-out; }}
.podium .medal {{ font-size:2.6rem; }}
.podium .pname {{ font-family:'Orbitron'; font-weight:700; font-size:1.05rem; color:#fff; margin-top:.3rem; }}
.podium .pscore {{ font-family:'Orbitron'; font-size:1.8rem; font-weight:900; }}
.podium.p1 {{ border-color: rgba(251,191,36,.7); box-shadow: 0 0 40px rgba(251,191,36,.3); padding-top:2rem; }}
.podium.p1 .pscore {{ color:#fde68a; }}
.podium.p2 .pscore {{ color:#e5e7eb; }}
.podium.p3 .pscore {{ color:#fdba74; }}

/* ---------- Flashcards ---------- */
.flash {{ min-height:300px; border-radius:28px; padding:2.2rem; display:flex; flex-direction:column; justify-content:center; align-items:center;
  text-align:center; animation: flipIn .55s cubic-bezier(.2,.8,.2,1); box-shadow: 0 30px 70px rgba(0,0,0,.45); }}
.flash.front {{ background: linear-gradient(145deg, rgba(91,33,182,.8), rgba(30,27,75,.88)); border:1px solid rgba(196,181,253,.4); }}
.flash.back {{ background: linear-gradient(145deg, rgba(14,116,144,.72), rgba(30,27,75,.9)); border:1px solid rgba(103,232,249,.45); }}
.flash .big {{ font-size:1.45rem; font-weight:700; color:#fff; line-height:1.45; margin:.8rem 0; }}
.flash .hint {{ font-family:'Orbitron'; font-size:.65rem; letter-spacing:.25em; color: rgba(255,255,255,.6); }}
@keyframes flipIn {{ from {{ transform: perspective(1200px) rotateY(90deg); opacity:.2; }} to {{ transform: perspective(1200px) rotateY(0); opacity:1; }} }}

/* ---------- Sidebar profile ---------- */
.profile {{ text-align:center; padding:1rem .6rem; border-radius:20px; background: var(--glass); border:1px solid var(--line); }}
.avatar {{ width:74px; height:74px; margin:0 auto .5rem; border-radius:50%; display:flex; align-items:center; justify-content:center;
  font-family:'Orbitron'; font-weight:900; font-size:1.5rem; color:#fff;
  background: radial-gradient(circle at 30% 30%, #f0abfc, #7c3aed 55%, #1e1b4b); box-shadow: 0 0 30px rgba(167,139,250,.6); }}
.feature {{ text-align:center; padding:1.1rem .8rem; border-radius:20px; background: var(--glass); border:1px solid var(--line); height:100%; }}
.feature .ic {{ font-size:2rem; }}
.feature .t {{ font-weight:700; margin-top:.3rem; color:#fff; }}
.feature .d {{ font-size:.85rem; color: var(--muted); }}
[data-testid="stExpander"] details {{ background: var(--glass); border:1px solid var(--line) !important; border-radius:16px; }}
</style>
<div class="cosmos">
  <div class="stars s1"></div><div class="stars s2"></div><div class="stars s3"></div>
  <div class="shoot a"></div><div class="shoot b"></div><div class="shoot c"></div>
  <div class="moon"></div><div class="planet"></div>
</div>
"""


# ══════════════════════════════════════════════════════════════
# State
# ══════════════════════════════════════════════════════════════
def init_state():
    defaults = {
        "student": None, "phase": "setup", "quiz": None, "quiz_id": None, "settings": {},
        "idx": 0, "answers": [], "revealed": False, "q_start": 0.0,
        "streak": 0, "best_streak": 0, "xp": 0, "saved": None,
        "session_xp": 0, "session_quizzes": 0, "login_error": "",
        "fc_quiz": None, "fc_order": [], "fc_pos": 0, "fc_flipped": False, "fc_known": set(),
    }
    for k, v in defaults.items():
        if k not in ss:
            ss[k] = v


# ══════════════════════════════════════════════════════════════
# Records — Google Sheet (permanent) with in-app fallback
# ══════════════════════════════════════════════════════════════
@st.cache_resource
def local_store():
    """Shared across all users until the app restarts (used when no Google Sheet)."""
    return {"records": [], "lock": threading.Lock()}


def sheets_configured():
    try:
        return "gcp_service_account" in st.secrets and bool(st.secrets.get("RECORDS_SHEET_URL"))
    except Exception:
        return False


@st.cache_resource(show_spinner=False)
def get_worksheet():
    import gspread

    gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
    ws = gc.open_by_url(st.secrets["RECORDS_SHEET_URL"]).sheet1
    if not ws.row_values(1):
        ws.append_row(RECORD_COLUMNS)
    return ws


@st.cache_data(ttl=30, show_spinner=False)
def load_sheet_records():
    return get_worksheet().get_all_records()


def save_record(rec):
    if sheets_configured():
        try:
            get_worksheet().append_row(
                [rec[c] for c in RECORD_COLUMNS], value_input_option="USER_ENTERED"
            )
            load_sheet_records.clear()
            return "sheet"
        except Exception as e:
            ss.sheet_error = str(e)[:200]
    store = local_store()
    with store["lock"]:
        store["records"].append(rec)
    return "local"


def all_records_df():
    rows = []
    if sheets_configured():
        try:
            rows.extend(load_sheet_records())
        except Exception as e:
            ss.sheet_error = str(e)[:200]
    store = local_store()
    with store["lock"]:
        rows.extend(list(store["records"]))
    df = pd.DataFrame(rows, columns=RECORD_COLUMNS) if rows else pd.DataFrame(columns=RECORD_COLUMNS)
    for col in ["Questions", "Correct", "Percentage", "XP"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    for col in ["Name", "Class", "Subject", "Date", "Time"]:
        df[col] = df[col].astype(str).str.strip()
    return df


def to_excel(df, sheet="Records"):
    from openpyxl.styles import Alignment, Font, PatternFill

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet)
        ws = writer.sheets[sheet]
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="5B21B6")
            cell.alignment = Alignment(horizontal="center")
        for col in ws.columns:
            width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 45)
        ws.freeze_panes = "A2"
    return buf.getvalue()


# ══════════════════════════════════════════════════════════════
# File reading
# ══════════════════════════════════════════════════════════════
@st.cache_data(show_spinner=False)
def extract_text(name: str, data: bytes) -> str:
    name = name.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((p.extract_text() or "") for p in reader.pages[:40])
    elif name.endswith(".docx"):
        import docx

        d = docx.Document(io.BytesIO(data))
        parts = [p.text for p in d.paragraphs]
        for table in d.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        text = "\n".join(parts)
    else:
        text = data.decode("utf-8", errors="ignore")
    return " ".join(text.split())


# ══════════════════════════════════════════════════════════════
# Groq quiz generation
# ══════════════════════════════════════════════════════════════
@st.cache_resource(show_spinner=False)
def groq_client(api_key: str):
    return Groq(api_key=api_key)


def build_prompt(source, from_material, n, difficulty, qtype, language):
    type_rule = {
        "Multiple Choice": "Every question has exactly 4 options.",
        "True / False": 'Every question has options exactly ["True", "False"] (translated if needed).',
        "Mixed": 'Mix 4-option questions and True/False questions (options ["True", "False"]).',
    }[qtype]
    basis = (
        f'Use ONLY the facts in this study material:\n"""{source}"""'
        if from_material
        else f'The topic is: "{source}"'
    )
    return f"""Create a quiz of exactly {n} questions.
{basis}

Rules:
- Difficulty: {difficulty}. {type_rule}
- Write all text in {language}.
- "answer" must be copied EXACTLY from one of the "options".
- Put the correct answer in a random position among the options.
- "explanation": 1-2 sentences on why the answer is correct.
- "subtopic": a 1-3 word sub-area the question tests (used to find weak areas).
- Questions must be accurate, clear and not repetitive.

Return ONLY JSON in this shape:
{{"title": "catchy quiz title", "subject": "school subject, e.g. Biology",
  "questions": [{{"question": "...", "options": ["...","...","...","..."], "answer": "...",
                  "explanation": "...", "subtopic": "..."}}]}}"""


def generate_quiz(api_key, model, source, from_material, n, difficulty, qtype, language):
    params = dict(
        model=model,
        messages=[
            {"role": "system", "content": "You are an expert teacher who writes excellent quizzes. Reply with valid JSON only."},
            {"role": "user", "content": build_prompt(source, from_material, n, difficulty, qtype, language)},
        ],
        temperature=0.6,
        max_tokens=4000,
        response_format={"type": "json_object"},
    )
    if model.startswith("openai/gpt-oss"):
        params["reasoning_effort"] = "low"  # keep hidden thinking short → more tokens for the quiz

    content = groq_client(api_key).chat.completions.create(**params).choices[0].message.content or ""
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("The AI didn't return a quiz. Please try again.")
    data = json.loads(content[start : end + 1])

    questions = []
    for q in data.get("questions", []):
        opts = list(dict.fromkeys(str(o).strip() for o in q.get("options", []) if str(o).strip()))
        ans = str(q.get("answer", "")).strip()
        if not str(q.get("question", "")).strip() or len(opts) < 2:
            continue
        if ans not in opts:
            ans = next((o for o in opts if o.lower() == ans.lower()), None)
            if ans is None:
                continue
        questions.append({
            "question": str(q["question"]).strip(),
            "options": opts,
            "answer": ans,
            "explanation": str(q.get("explanation", "")).strip(),
            "subtopic": str(q.get("subtopic", "General")).strip() or "General",
        })
    if not questions:
        raise ValueError("The AI returned no usable questions. Please try again.")
    return {
        "title": str(data.get("title") or "Cosmic Quiz").strip(),
        "subject": str(data.get("subject") or "General Knowledge").strip(),
        "questions": questions[:n],
    }


def friendly_error(e):
    err = str(e)
    low = err.lower()
    if "429" in err or "rate_limit" in low or "rate limit" in low:
        return "⏳ Groq's free limit was reached. Wait a minute and try again, or use fewer questions / shorter notes."
    if "401" in err or "invalid_api_key" in low or "invalid api key" in low:
        print("[QuizCraft] Groq rejected the API key (401). Update GROQ_API_KEY in Settings → Secrets.")
        return "🛸 Mission control can't connect right now. Please try again later or let your teacher know."
    if "model" in low and ("not found" in low or "decommission" in low or "does not exist" in low):
        return "🛰️ That AI engine isn't available on the free plan anymore. Pick another engine."
    if isinstance(e, json.JSONDecodeError):
        return "🌀 The AI response was garbled. Please try again."
    if isinstance(e, ValueError):
        return f"🌀 {err}"
    return "💥 Something went wrong while contacting the AI. Please try again."


# ══════════════════════════════════════════════════════════════
# Certificate (PDF)
# ══════════════════════════════════════════════════════════════
def make_certificate(name, klass, subject, title, score, total, pct, grade, rank, date_str, cert_id):
    from reportlab.lib.colors import Color, HexColor
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    # Unicode font for non-English names if available, otherwise built-in fonts
    uni = None
    for path in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"]:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("UniBold", path))
                uni = "UniBold"
                break
            except Exception:
                pass

    def font_for(text, default):
        if all(ord(ch) < 256 for ch in text):
            return default, text
        if uni:
            return uni, text
        return default, text.encode("latin-1", "replace").decode("latin-1")

    def fit(c, text, font, size, max_w, min_size=12):
        while size > min_size and c.stringWidth(text, font, size) > max_w:
            size -= 1
        return size

    W, H = landscape(A4)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(W, H))
    c.setTitle(f"QuizCraft Cosmos Certificate - {name}")

    # Deep space background + nebula glows
    c.setFillColor(HexColor("#07061a"))
    c.rect(0, 0, W, H, fill=1, stroke=0)
    for cx, cy, r, (cr, cg, cb) in [
        (W * .15, H * .8, 260, (.49, .23, .93)),
        (W * .88, H * .25, 240, (.86, .15, .47)),
        (W * .6, H * .95, 200, (.13, .83, .93)),
    ]:
        for i in range(14):
            c.setFillColor(Color(cr, cg, cb, alpha=0.028))
            c.circle(cx, cy, r * (1 - i / 14), fill=1, stroke=0)

    rng = random.Random(cert_id)
    for _ in range(260):
        c.setFillColor(Color(1, 1, 1, alpha=rng.uniform(.15, .85)))
        c.circle(rng.uniform(0, W), rng.uniform(0, H), rng.choice([.35, .5, .7, 1.0, 1.4]), fill=1, stroke=0)

    # Planet with ring (bottom-left)
    px, py = 100, 205
    for i in range(20):
        c.setFillColor(Color(.55 - i * .012, .36 - i * .01, .96 - i * .02, alpha=.9))
        c.circle(px, py, 40 - i * 1.2, fill=1, stroke=0)
    c.saveState()
    c.translate(px, py)
    c.rotate(-18)
    c.setStrokeColor(Color(.98, .75, .14, alpha=.7))
    c.setLineWidth(2)
    c.ellipse(-66, -13, 66, 13, stroke=1, fill=0)
    c.restoreState()

    # Gold frame
    gold = HexColor("#e9c46a")
    c.setStrokeColor(gold)
    c.setLineWidth(3)
    c.roundRect(22, 22, W - 44, H - 44, 14, stroke=1, fill=0)
    c.setLineWidth(.8)
    c.roundRect(32, 32, W - 64, H - 64, 10, stroke=1, fill=0)

    # Text
    c.setFillColor(HexColor("#a5f3fc"))
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(W / 2, H - 72, "Q U I Z C R A F T    C O S M O S")
    c.setFillColor(gold)
    c.setFont("Times-Bold", 40)
    c.drawCentredString(W / 2, H - 122, "CERTIFICATE OF ACHIEVEMENT")

    c.setFillColor(HexColor("#d8d4ff"))
    c.setFont("Helvetica", 14)
    c.drawCentredString(W / 2, H - 165, "This certificate is proudly presented to")

    f, txt = font_for(name, "Times-BoldItalic")
    size = fit(c, txt, f, 46, W - 220)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont(f, size)
    c.drawCentredString(W / 2, H - 222, txt)
    c.setStrokeColor(Color(.91, .77, .42, alpha=.8))
    c.setLineWidth(1)
    c.line(W / 2 - 220, H - 236, W / 2 + 220, H - 236)

    c.setFillColor(HexColor("#d8d4ff"))
    c.setFont("Helvetica", 14)
    line = f"of Class {klass}, for successfully completing the mission" if klass else "for successfully completing the mission"
    f, txt = font_for(line, "Helvetica")
    c.setFont(f, 14)
    c.drawCentredString(W / 2, H - 266, txt)

    f, txt = font_for(f"{title}  ·  {subject}", "Helvetica-Bold")
    size = fit(c, txt, f, 22, W - 200)
    c.setFillColor(HexColor("#67e8f9"))
    c.setFont(f, size)
    c.drawCentredString(W / 2, H - 300, txt)

    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(W / 2, H - 336, f"Score: {score} / {total}   ({pct:.0f}%)")
    c.setFillColor(HexColor("#f0abfc"))
    c.setFont("Helvetica-Oblique", 14)
    c.drawCentredString(W / 2, H - 360, f"Rank earned: {rank}")

    # Grade seal
    sx, sy = W / 2, 105
    for i, a in enumerate([.12, .2, .35]):
        c.setFillColor(Color(.91, .77, .42, alpha=a))
        c.circle(sx, sy, 50 - i * 6, fill=1, stroke=0)
    c.setStrokeColor(gold)
    c.setLineWidth(2)
    c.circle(sx, sy, 40, stroke=1, fill=0)
    c.setFillColor(HexColor("#fff7d6"))
    c.setFont("Times-Bold", 28)
    c.drawCentredString(sx, sy - 6, grade)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(sx, sy - 22, "GRADE")

    # Date & signature
    c.setStrokeColor(Color(.91, .77, .42, alpha=.8))
    c.line(150, 110, 330, 110)
    c.line(W - 330, 110, W - 150, 110)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica", 12)
    c.drawCentredString(240, 117, date_str)
    c.setFont("Times-Italic", 16)
    c.drawCentredString(W - 240, 117, "QuizCraft AI")
    c.setFillColor(HexColor("#a5a1c9"))
    c.setFont("Helvetica", 9)
    c.drawCentredString(240, 96, "DATE")
    c.drawCentredString(W - 240, 96, "MISSION CONTROL")
    c.setFont("Helvetica", 8)
    c.drawCentredString(W / 2, 40, f"Certificate ID: {cert_id}")

    c.showPage()
    c.save()
    return buf.getvalue()


# ══════════════════════════════════════════════════════════════
# Small visual components
# ══════════════════════════════════════════════════════════════
def ring_svg(pct, uid, size=170, label="SCORE"):
    r = 70
    circ = 2 * math.pi * r
    off = circ * (1 - max(0, min(100, pct)) / 100)
    return f"""<svg width="{size}" height="{size}" viewBox="0 0 180 180">
<defs><linearGradient id="g{uid}" x1="0" y1="0" x2="1" y2="1">
<stop offset="0%" stop-color="#a78bfa"/><stop offset="55%" stop-color="#f472b6"/><stop offset="100%" stop-color="#22d3ee"/>
</linearGradient></defs>
<circle cx="90" cy="90" r="{r}" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="13"/>
<circle cx="90" cy="90" r="{r}" fill="none" stroke="url(#g{uid})" stroke-width="13" stroke-linecap="round"
stroke-dasharray="{circ:.1f}" stroke-dashoffset="{off:.1f}" transform="rotate(-90 90 90)"
style="filter: drop-shadow(0 0 8px rgba(244,114,182,.7))"/>
<text x="90" y="95" text-anchor="middle" fill="#fff" font-family="Orbitron" font-weight="900" font-size="34">{pct:.0f}%</text>
<text x="90" y="120" text-anchor="middle" fill="#a5a1c9" font-family="Orbitron" font-size="10" letter-spacing="3">{label}</text>
</svg>"""


def timer_svg(remaining, limit):
    frac = remaining / limit if limit else 1
    color = "#22d3ee" if frac > .5 else "#fbbf24" if frac > .25 else "#fb7185"
    r = 34
    circ = 2 * math.pi * r
    off = circ * (1 - frac)
    val = "∞" if not limit else str(int(math.ceil(remaining)))
    return f"""<div class="timer"><svg viewBox="0 0 84 84">
<circle cx="42" cy="42" r="{r}" fill="rgba(10,8,30,.6)" stroke="rgba(255,255,255,.08)" stroke-width="7"/>
<circle cx="42" cy="42" r="{r}" fill="none" stroke="{color}" stroke-width="7" stroke-linecap="round"
stroke-dasharray="{circ:.1f}" stroke-dashoffset="{off:.1f}" transform="rotate(-90 42 42)"/>
<text x="42" y="49" text-anchor="middle" fill="#fff" font-family="Orbitron" font-weight="700" font-size="20">{val}</text>
</svg><div class="timer-label">SECONDS</div></div>"""


def stat_tiles(items):
    tiles = "".join(f'<div class="stat"><div class="v">{v}</div><div class="l">{l}</div></div>' for v, l in items)
    md(f'<div class="stats">{tiles}</div>')


def style_fig(fig, height=300, title=None):
    fig.update_layout(
        title=dict(text=title, font=dict(family="Orbitron", size=14, color="#e9d5ff")) if title else None,
        height=height, margin=dict(l=10, r=10, t=45 if title else 10, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Space Grotesk, sans-serif", color="#e9e7ff"),
        hoverlabel=dict(bgcolor="#1e1b4b", font_color="#fff"),
    )
    fig.update_xaxes(gridcolor="rgba(167,139,250,.12)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(167,139,250,.12)", zeroline=False)
    return fig


def show_fig(fig, key):
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False}, key=key)


# ══════════════════════════════════════════════════════════════
# Game logic (callbacks)
# ══════════════════════════════════════════════════════════════
def do_login():
    name = " ".join(ss.get("login_name", "").split()).title()
    klass = " ".join(ss.get("login_class", "").split()).upper()
    if len(name) < 2:
        ss.login_error = "Please enter your name (at least 2 letters)."
        return
    if not klass:
        ss.login_error = "Please enter your class / section."
        return
    ss.student = {"name": name[:40], "class": klass[:20]}
    ss.login_error = ""


def do_logout():
    for k in ["student", "quiz", "quiz_id", "fc_quiz"]:
        ss[k] = None
    ss.phase = "setup"
    ss.session_xp = 0
    ss.session_quizzes = 0


def set_topic(t):
    ss.topic_input = t.split(" ", 1)[1] if " " in t else t


def start_play():
    ss.phase = "play"
    ss.idx = 0
    ss.answers = []
    ss.revealed = False
    ss.streak = 0
    ss.best_streak = 0
    ss.xp = 0
    ss.saved = None
    ss.attempt_id = uuid.uuid4().hex[:6]
    ss.q_start = time.time()


def to_setup():
    ss.phase = "setup"


def go_nav(target):
    ss.nav = target


def record_answer(choice, elapsed, timed_out=False):
    if ss.revealed:
        return
    q = ss.quiz["questions"][ss.idx]
    limit = ss.settings.get("timer", 0)
    correct = (choice == q["answer"]) and not timed_out
    gained = 0
    if correct:
        ss.streak += 1
        ss.best_streak = max(ss.best_streak, ss.streak)
        gained = BASE_XP.get(ss.settings.get("difficulty"), 100)
        if limit:
            gained += int(50 * max(0, limit - elapsed) / limit)
        gained += min(60, 15 * (ss.streak - 1))
    else:
        ss.streak = 0
    ss.xp += gained
    ss.answers.append({
        "selected": choice, "correct": correct, "timed_out": timed_out, "xp": gained,
        "time": round(min(elapsed, limit) if limit else elapsed, 1),
    })
    ss.revealed = True


def lock_answer(choice):
    elapsed = time.time() - ss.q_start
    limit = ss.settings.get("timer", 0)
    timed_out = bool(limit) and elapsed > limit + 1.5
    record_answer(None if timed_out else choice, elapsed, timed_out)


def next_question():
    if ss.idx + 1 >= len(ss.quiz["questions"]):
        ss.phase = "results"
    else:
        ss.idx += 1
        ss.revealed = False
        ss.q_start = time.time()


@st.fragment(run_every=1)
def timer_fragment(limit):
    if ss.get("phase") != "play" or ss.get("revealed"):
        return
    remaining = max(0.0, limit - (time.time() - ss.q_start))
    md(timer_svg(remaining, limit))
    if remaining <= 0:
        record_answer(None, float(limit), timed_out=True)
        st.rerun()


# ══════════════════════════════════════════════════════════════
# Pages
# ══════════════════════════════════════════════════════════════
def render_hero(compact=False):
    sub = "" if compact else '<div class="sub">Turn any topic, notes or document into a timed space mission ✨</div>'
    md(f"""<div class="hero"><div class="kicker">AI-POWERED LEARNING STATION</div>
<div class="title">QUIZCRAFT COSMOS</div>{sub}</div>""")


def render_login():
    _, mid, _ = st.columns([1, 1.6, 1])
    with mid:
        with st.container(key="panel_login"):
            md("""<div style="text-align:center">
<div class="panel-title" style="font-size:1.15rem">🎫 BOARDING PASS</div>
<div class="muted" style="margin-bottom:.6rem">Register as an explorer to start your missions</div></div>""")
            st.text_input("👩‍🚀 Explorer name", key="login_name", placeholder="e.g. Ayesha Khan", max_chars=40)
            st.text_input("🏫 Class / Section", key="login_class", placeholder="e.g. 9-B", max_chars=20)
            if ss.login_error:
                st.error(ss.login_error)
            st.button("🚀 Board the ship", type="primary", on_click=do_login)
    st.write("")
    cols = st.columns(4)
    feats = [
        ("⏱️", "Timed missions", "One question at a time with streaks & XP"),
        ("📄", "Learn from notes", "Upload a PDF or Word file"),
        ("🏆", "Galactic leaderboard", "See how your class ranks"),
        ("🎓", "Star certificates", "Download a PDF certificate"),
    ]
    for col, (ic, t, d) in zip(cols, feats):
        with col:
            md(f'<div class="feature"><div class="ic">{ic}</div><div class="t">{t}</div><div class="d">{d}</div></div>')


def render_sidebar():
    with st.sidebar:
        md('<div style="text-align:center;font-family:Orbitron;font-weight:900;font-size:1.2rem;'
           'letter-spacing:.12em;margin:.3rem 0 1rem;color:#e9d5ff">🪐 QUIZCRAFT</div>')
        if ss.student:
            s = ss.student
            md(f"""<div class="profile"><div class="avatar">{esc(initials(s['name']))}</div>
<div style="font-weight:700;font-size:1.1rem;color:#fff">{esc(s['name'])}</div>
<div class="muted">Class {esc(s['class'])}</div>
<div style="margin-top:.7rem"><span class="chip gold">⭐ {ss.session_xp} XP</span>
<span class="chip cyan">🎯 {ss.session_quizzes} missions</span></div></div>""")
            st.write("")
            st.button("🔄 Switch explorer", on_click=do_logout)
        st.divider()
        if sheets_configured() and not ss.get("sheet_error"):
            st.success("☁️ Records sync to Google Sheet", icon="✅")
        elif sheets_configured():
            st.warning("Google Sheet unreachable — saving in-app for now.")
        else:
            st.info("💾 Records are kept in the app. Download them as Excel from **My Records** "
                    "or **Leaderboard** (they reset if the app restarts).")
        with st.expander("✨ How XP works"):
            st.markdown(
                "- **Correct answer:** 80 / 100 / 130 XP (Easy / Medium / Hard)\n"
                "- **Speed bonus:** up to +50 XP when the timer is on\n"
                "- **Streak bonus:** +15 XP per answer in a row (max +60)"
            )
        st.caption("Powered by Groq ⚡ free AI models")


# ---------- Mission: setup ----------
def render_setup():
    api_key = secret("GROQ_API_KEY")
    if not api_key:
        # Owner-only hint goes to the server logs (Manage app → logs), never to students
        print("[QuizCraft] GROQ_API_KEY is missing. Add it in Streamlit Cloud: app ⋮ → Settings → Secrets.")
        md("""<div class="glass" style="text-align:center;padding:1.6rem;border-color:rgba(167,139,250,.5)">
<div style="font-size:2.4rem">🛸</div>
<div class="rank-title" style="font-size:1.4rem">Mission control is warming up</div>
<div class="muted">Quizzes will be available shortly. Please check back in a little while or let your teacher know.</div>
</div>""")
        st.write("")

    with st.container(key="panel_source"):
        md('<div class="panel-title">🛰️ MISSION SOURCE</div>')
        mode = st.radio("Source", ["💡 Topic", "📝 Paste notes", "📄 Upload file"], horizontal=True,
                        key="src_mode", label_visibility="collapsed")
        source, from_material = "", False
        if mode == "💡 Topic":
            source = st.text_input("What do you want to master?", key="topic_input",
                                   placeholder="e.g. Photosynthesis, Newton's laws, World War II…")
            cols = st.columns(len(QUICK_TOPICS))
            for col, t in zip(cols, QUICK_TOPICS):
                col.button(t, key=f"qt_{t}", on_click=set_topic, args=(t,))
        elif mode == "📝 Paste notes":
            source = st.text_area("Paste your notes, an article or a chapter", key="notes_input", height=200,
                                  placeholder="The quiz will be built only from this text…")
            from_material = True
        else:
            up = st.file_uploader("Upload a PDF, Word (.docx) or text file", type=["pdf", "docx", "txt"])
            from_material = True
            if up is not None:
                try:
                    source = extract_text(up.name, up.getvalue())
                    if source:
                        st.caption(f"✅ Read {len(source):,} characters from **{esc(up.name)}**")
                        with st.expander("Preview extracted text"):
                            st.write(source[:1200] + ("…" if len(source) > 1200 else ""))
                    else:
                        st.warning("No text found. Scanned/image PDFs can't be read — try a text-based file.")
                except Exception:
                    st.error("Couldn't read that file. Please try another one.")

    st.write("")
    with st.container(key="panel_settings"):
        md('<div class="panel-title">⚙️ MISSION SETTINGS</div>')
        c1, c2, c3 = st.columns(3)
        model_label = c1.selectbox("AI engine", list(MODELS))
        difficulty = c2.select_slider("Difficulty", ["Easy", "Medium", "Hard"], value="Medium")
        num_q = c3.slider("Questions", 3, 15, 8)
        c4, c5, c6 = st.columns(3)
        qtype = c4.selectbox("Question type", ["Multiple Choice", "True / False", "Mixed"])
        language = c5.selectbox("Language", LANGUAGES)
        timer_label = c6.selectbox("Timer per question", list(TIMERS), index=2)

    st.write("")
    if st.button("🚀 GENERATE MISSION", type="primary", disabled=not api_key):
        source = (source or "").strip()
        if not source:
            st.warning("Give your mission a topic, notes or a file first.")
            return
        if len(source) > MAX_SOURCE_CHARS:
            source = source[:MAX_SOURCE_CHARS]
            st.info(f"Long text — using the first {MAX_SOURCE_CHARS:,} characters to stay within free limits.")
        with st.spinner("🛸 Mission control is building your quiz…"):
            try:
                quiz = generate_quiz(str(api_key), MODELS[model_label], source, from_material,
                                     num_q, difficulty, qtype, language)
            except Exception as e:
                st.error(friendly_error(e))
                return
        ss.quiz = quiz
        ss.quiz_id = uuid.uuid4().hex[:8]
        ss.settings = {
            "difficulty": difficulty, "timer": TIMERS[timer_label], "model": model_label,
            "language": language, "qtype": qtype,
        }
        ss.phase = "ready"
        st.rerun()


# ---------- Mission: briefing ----------
def render_ready():
    quiz, s = ss.quiz, ss.settings
    timer_txt = f"{s['timer']} sec / question" if s["timer"] else "No timer"
    md(f"""<div class="glass" style="text-align:center;padding:2rem">
<div class="hud-label">MISSION BRIEFING</div>
<div class="rank-title" style="margin:.4rem 0">{esc(quiz['title'])}</div>
<div style="margin:.6rem 0 1rem"><span class="chip">📚 {esc(quiz['subject'])}</span>
<span class="chip cyan">🧩 {len(quiz['questions'])} questions</span>
<span class="chip gold">🔥 {esc(s['difficulty'])}</span><span class="chip">⏱️ {timer_txt}</span></div>
<div class="muted">Answer fast for bonus XP and keep your streak alive. Ready, explorer?</div></div>""")
    st.write("")
    c1, c2 = st.columns([3, 1])
    c1.button("🚀 LAUNCH MISSION", type="primary", on_click=start_play)
    c2.button("↩ Back", on_click=to_setup)


# ---------- Mission: play ----------
def render_play():
    qs = ss.quiz["questions"]
    i, n = ss.idx, len(qs)
    q = qs[i]
    limit = ss.settings.get("timer", 0)
    done = i + (1 if ss.revealed else 0)
    progress = done / n * 100

    left, right = st.columns([5, 1.1], vertical_alignment="center")
    with left:
        md(f"""<div class="hud">
<div class="hud-item"><span class="hud-label">QUESTION</span><span class="hud-val">{i + 1} / {n}</span></div>
<div class="hud-item"><span class="hud-label">STREAK</span><span class="hud-val">🔥 {ss.streak}</span></div>
<div class="hud-item"><span class="hud-label">XP</span><span class="hud-val">⭐ {ss.xp}</span></div></div>""")
    with right:
        if limit and not ss.revealed:
            timer_fragment(limit)
        else:
            last = ss.answers[-1]["time"] if ss.revealed and ss.answers else 0
            md(timer_svg(max(0, limit - last) if limit else 0, limit))

    md(f"""<div class="track"><div class="track-fill" style="width:{progress:.1f}%"></div>
<div class="rocket" style="left:{max(2, progress):.1f}%">🚀</div></div>""")

    md(f"""<div class="q-card"><span class="chip">Q{i + 1}</span><span class="chip cyan">{esc(q['subtopic'])}</span>
<span class="chip gold">{esc(ss.settings.get('difficulty', ''))}</span>
<div class="q-title">{esc(q['question'])}</div></div>""")

    if not ss.revealed:
        choice = st.radio("Choose an answer", q["options"], index=None,
                          key=f"ans_{ss.quiz_id}_{ss.get('attempt_id', '')}_{i}", label_visibility="collapsed")
        st.write("")
        c1, c2 = st.columns([3, 1])
        c1.button("🔒 LOCK IN ANSWER", type="primary", disabled=choice is None,
                  on_click=lock_answer, args=(choice,))
        c2.button("🛑 Abort mission", on_click=to_setup)
    else:
        a = ss.answers[-1]
        if a["timed_out"]:
            cls, head = "late", "⏱️ Time's up!"
        elif a["correct"]:
            cls, head = "good", f"✨ Brilliant! +{a['xp']} XP"
        else:
            cls, head = "bad", "💥 Not quite, explorer"
        opts_html = ""
        for opt in q["options"]:
            if opt == q["answer"]:
                opts_html += f'<div class="opt right">✅ {esc(opt)}</div>'
            elif opt == a["selected"]:
                opts_html += f'<div class="opt wrong">❌ {esc(opt)}</div>'
            else:
                opts_html += f'<div class="opt">• {esc(opt)}</div>'
        streak_txt = f" · 🔥 {ss.streak} in a row!" if a["correct"] and ss.streak >= 2 else ""
        explain = f'<div class="explain">💡 {esc(q["explanation"])}</div>' if q["explanation"] else ""
        md(f"""<div class="feedback {cls}"><h3>{head}</h3>
<div class="muted">Answered in {a['time']}s{streak_txt}</div>{opts_html}{explain}</div>""")
        last = i == n - 1
        st.button("🏁 VIEW MISSION REPORT" if last else "NEXT QUESTION  →", type="primary", on_click=next_question)


# ---------- Mission: results ----------
def render_results():
    quiz, s, student = ss.quiz, ss.settings, ss.student
    qs, answers = quiz["questions"], ss.answers
    n = len(qs)
    score = sum(a["correct"] for a in answers)
    pct = round(score / n * 100, 1) if n else 0
    grade = grade_for(pct)
    icon, rank = rank_for(pct)
    timed = sum(a["timed_out"] for a in answers)
    avg_time = sum(a["time"] for a in answers) / max(1, len(answers))
    now = now_local()

    if ss.saved is None:
        rec = {
            "Date": now.strftime("%Y-%m-%d"), "Time": now.strftime("%H:%M"),
            "Name": student["name"], "Class": student["class"], "Subject": quiz["subject"],
            "Topic": quiz["title"], "Difficulty": s.get("difficulty", ""), "Questions": n,
            "Correct": score, "Percentage": pct, "Grade": grade, "XP": ss.xp,
            "Model": s.get("model", "").split("·")[0].strip(" 🌌⚡🌏"),
        }
        ss.saved = save_record(rec)
        ss.session_xp += ss.xp
        ss.session_quizzes += 1
        st.toast("Result saved to Google Sheet ☁️" if ss.saved == "sheet" else "Result saved in the app 💾", icon="✅")
        if pct >= 70:
            st.balloons()

    md(f"""<div class="glass"><div class="result-hero">{ring_svg(pct, 'res')}
<div><div class="hud-label">MISSION COMPLETE · {esc(quiz['subject'])}</div>
<div class="rank-title">{icon} {rank}</div>
<div style="font-size:1.05rem;color:#fff;margin:.3rem 0">{esc(student['name'])} · Class {esc(student['class'])}</div>
<div><span class="chip gold">Grade {grade}</span><span class="chip cyan">{esc(quiz['title'])}</span></div>
</div></div></div>""")

    stat_tiles([
        (f"{score}/{n}", "Score"), (f"{pct:.0f}%", "Accuracy"), (f"🔥 {ss.best_streak}", "Best streak"),
        (f"⭐ {ss.xp}", "XP earned"), (f"{avg_time:.1f}s", "Avg time"),
    ])

    c1, c2 = st.columns(2)
    with c1:
        with st.container(key="panel_chart1"):
            fig = go.Figure(go.Pie(
                labels=["Correct", "Wrong", "Timed out"], values=[score, n - score - timed, timed], hole=.62,
                marker=dict(colors=["#34d399", "#fb7185", "#fbbf24"], line=dict(color="#07061a", width=3)),
                textinfo="value", sort=False,
            ))
            fig.add_annotation(text=f"<b>{score}/{n}</b>", showarrow=False, font=dict(size=24, family="Orbitron", color="#fff"))
            show_fig(style_fig(fig, 290, "ANSWER BREAKDOWN"), "pie")
    with c2:
        with st.container(key="panel_chart2"):
            colors = ["#34d399" if a["correct"] else ("#fbbf24" if a["timed_out"] else "#fb7185") for a in answers]
            fig = go.Figure(go.Bar(x=[f"Q{k + 1}" for k in range(len(answers))], y=[a["time"] for a in answers],
                                   marker=dict(color=colors, line=dict(width=0)),
                                   hovertemplate="%{x}: %{y}s<extra></extra>"))
            fig.update_yaxes(title="seconds")
            show_fig(style_fig(fig, 290, "TIME PER QUESTION"), "bar")

    # Weak areas by subtopic
    topics = {}
    for q, a in zip(qs, answers):
        t = topics.setdefault(q["subtopic"], [0, 0])
        t[0] += int(a["correct"])
        t[1] += 1
    if len(topics) > 1:
        names = list(topics)
        acc = [round(topics[t][0] / topics[t][1] * 100) for t in names]
        order = sorted(range(len(names)), key=lambda k: acc[k])
        with st.container(key="panel_chart3"):
            fig = go.Figure(go.Bar(
                y=[names[k] for k in order], x=[acc[k] for k in order], orientation="h",
                marker=dict(color=[acc[k] for k in order], colorscale=[[0, "#fb7185"], [.5, "#fbbf24"], [1, "#34d399"]], cmin=0, cmax=100),
                hovertemplate="%{y}: %{x}%<extra></extra>",
            ))
            fig.update_xaxes(range=[0, 100], ticksuffix="%")
            show_fig(style_fig(fig, 80 + 38 * len(names), "STRENGTHS & WEAK AREAS"), "topics")
            weak = [names[k] for k in order if acc[k] < 60]
            if weak:
                st.caption(f"🎯 Focus next on: **{', '.join(weak[:3])}**")

    st.write("")
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        cert = make_certificate(
            student["name"], student["class"], quiz["subject"], quiz["title"], score, n, pct, grade,
            rank, now.strftime("%d %B %Y"), f"QC-{ss.quiz_id}-{ss.get('attempt_id', '')}".upper(),
        )
        st.download_button("🎓 Certificate", cert, file_name=f"Certificate {student['name']}.pdf",
                           mime="application/pdf", type="primary")
    b2.button("🃏 Flashcards", on_click=go_nav, args=(NAV[1],))
    b3.button("🔁 Retry mission", on_click=start_play)
    b4.button("✨ New mission", on_click=to_setup)

    st.write("")
    md('<div class="panel-title">🔍 MISSION REVIEW</div>')
    for k, (q, a) in enumerate(zip(qs, answers)):
        mark = "✅" if a["correct"] else ("⏱️" if a["timed_out"] else "❌")
        with st.expander(f"{mark}  Q{k + 1}. {q['question']}"):
            your = "— (time ran out)" if a["timed_out"] else a["selected"]
            st.markdown(f"**Your answer:** {your}  \n**Correct answer:** {q['answer']}")
            if q["explanation"]:
                st.info(q["explanation"], icon="💡")


def page_mission():
    {"setup": render_setup, "ready": render_ready, "play": render_play, "results": render_results}[ss.phase]()


# ---------- Flashcards ----------
def fc_move(step):
    ss.fc_pos = (ss.fc_pos + step) % len(ss.fc_order)
    ss.fc_flipped = False


def fc_flip():
    ss.fc_flipped = not ss.fc_flipped


def fc_mark(known):
    card = ss.fc_order[ss.fc_pos]
    if known:
        ss.fc_known.add(card)
    else:
        ss.fc_known.discard(card)
    fc_move(1)


def fc_shuffle():
    random.shuffle(ss.fc_order)
    ss.fc_pos = 0
    ss.fc_flipped = False


def page_flashcards():
    if not ss.quiz:
        md("""<div class="glass" style="text-align:center;padding:2.5rem">
<div style="font-size:3rem">🃏</div><div class="rank-title">No deck yet</div>
<div class="muted">Generate a mission first — its questions become your flashcards.</div></div>""")
        st.write("")
        st.button("🚀 Create a mission", type="primary", on_click=go_nav, args=(NAV[0],))
        return

    qs = ss.quiz["questions"]
    if ss.fc_quiz != ss.quiz_id:
        ss.fc_quiz, ss.fc_order, ss.fc_pos, ss.fc_flipped, ss.fc_known = ss.quiz_id, list(range(len(qs))), 0, False, set()

    card_i = ss.fc_order[ss.fc_pos]
    q = qs[card_i]
    n = len(qs)
    known = len(ss.fc_known)

    md(f"""<div style="text-align:center;margin-bottom:.8rem"><span class="chip">📚 {esc(ss.quiz['title'])}</span>
<span class="chip cyan">Card {ss.fc_pos + 1} / {n}</span><span class="chip gold">🧠 Mastered {known} / {n}</span></div>
<div class="track" style="margin:.2rem 0 1.2rem"><div class="track-fill" style="width:{known / n * 100:.0f}%"></div></div>""")

    _, mid, _ = st.columns([1, 4, 1])
    with mid:
        if not ss.fc_flipped:
            md(f"""<div class="flash front"><div class="hint">QUESTION · {esc(q['subtopic'])}</div>
<div class="big">{esc(q['question'])}</div><div class="hint">TAP FLIP TO REVEAL</div></div>""")
        else:
            exp = f'<div style="color:#dbeafe;margin-top:.4rem">{esc(q["explanation"])}</div>' if q["explanation"] else ""
            md(f"""<div class="flash back"><div class="hint">ANSWER</div>
<div class="big">✨ {esc(q['answer'])}</div>{exp}</div>""")
        st.write("")
        c1, c2, c3 = st.columns(3)
        c1.button("◀ Prev", on_click=fc_move, args=(-1,))
        c2.button("🔄 Flip", type="primary", on_click=fc_flip)
        c3.button("Next ▶", on_click=fc_move, args=(1,))
        c4, c5, c6 = st.columns(3)
        c4.button("✅ Got it", on_click=fc_mark, args=(True,))
        c5.button("🔁 Still learning", on_click=fc_mark, args=(False,))
        c6.button("🔀 Shuffle", on_click=fc_shuffle)
    if known == n:
        st.success("🌟 You've mastered the whole deck! Try the mission again for a higher score.")


# ---------- Leaderboard ----------
def page_leaderboard():
    df = all_records_df()
    if df.empty:
        md("""<div class="glass" style="text-align:center;padding:2.5rem"><div style="font-size:3rem">🏆</div>
<div class="rank-title">The galaxy awaits its first champion</div>
<div class="muted">Complete a mission to claim the top spot.</div></div>""")
        return

    c1, c2 = st.columns(2)
    classes = ["All classes"] + sorted(df["Class"].unique())
    subjects = ["All subjects"] + sorted(df["Subject"].unique())
    default_class = classes.index(ss.student["class"]) if ss.student and ss.student["class"] in classes else 0
    cls = c1.selectbox("🏫 Class", classes, index=default_class)
    subj = c2.selectbox("📚 Subject", subjects)
    view = df.copy()
    if cls != "All classes":
        view = view[view["Class"] == cls]
    if subj != "All subjects":
        view = view[view["Subject"] == subj]
    if view.empty:
        st.info("No records match these filters yet.")
        return

    board = (view.groupby(["Name", "Class"])
             .agg(Best=("Percentage", "max"), Average=("Percentage", "mean"),
                  Missions=("Percentage", "size"), XP=("XP", "sum"))
             .reset_index().sort_values(["Best", "Average", "XP"], ascending=False).reset_index(drop=True))
    board.insert(0, "Rank", range(1, len(board) + 1))

    stat_tiles([
        (len(view), "Missions flown"), (len(board), "Explorers"),
        (f"{view['Percentage'].mean():.0f}%", "Average score"), (f"{int(view['XP'].sum()):,}", "Total XP"),
    ])

    top = board.head(3).to_dict("records")
    if top:
        slots = [(1, "🥈", "p2"), (0, "🥇", "p1"), (2, "🥉", "p3")]
        cols = st.columns(3, vertical_alignment="bottom")
        for col, (k, medal, cls_name) in zip(cols, slots):
            if k < len(top):
                r = top[k]
                with col:
                    md(f"""<div class="podium {cls_name}"><div class="medal">{medal}</div>
<div class="pname">{esc(str(r['Name']))}</div><div class="muted">Class {esc(str(r['Class']))}</div>
<div class="pscore">{r['Best']:.0f}%</div><div class="muted">⭐ {int(r['XP']):,} XP · {int(r['Missions'])} missions</div></div>""")

    st.write("")
    st.dataframe(
        board, hide_index=True,
        column_config={
            "Rank": st.column_config.NumberColumn("🏅 Rank", width="small"),
            "Best": st.column_config.NumberColumn("Best %", format="%.0f%%"),
            "Average": st.column_config.ProgressColumn("Average", min_value=0, max_value=100, format="%.0f%%"),
            "XP": st.column_config.NumberColumn("⭐ XP", format="%d"),
        },
    )
    st.download_button("⬇️ Download records (Excel)", to_excel(view[RECORD_COLUMNS]),
                       file_name="quizcraft_records.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ---------- My records ----------
def page_records():
    s = ss.student
    df = all_records_df()
    mine = df[(df["Name"].str.lower() == s["name"].lower()) & (df["Class"].str.upper() == s["class"].upper())]
    md(f'<div class="panel-title" style="text-align:center">📜 MISSION LOG · {esc(s["name"])} · CLASS {esc(s["class"])}</div>')
    if mine.empty:
        md("""<div class="glass" style="text-align:center;padding:2.5rem"><div style="font-size:3rem">🛰️</div>
<div class="rank-title">No missions logged yet</div><div class="muted">Your results will appear here after each quiz.</div></div>""")
        return

    stat_tiles([
        (len(mine), "Missions"), (f"{mine['Percentage'].max():.0f}%", "Best score"),
        (f"{mine['Percentage'].mean():.0f}%", "Average"), (f"⭐ {int(mine['XP'].sum()):,}", "Total XP"),
    ])
    with st.container(key="panel_history"):
        m = mine.reset_index(drop=True)
        fig = go.Figure(go.Scatter(
            x=list(range(1, len(m) + 1)), y=m["Percentage"], mode="lines+markers",
            line=dict(color="#f472b6", width=3, shape="spline"),
            marker=dict(size=11, color=m["Percentage"], colorscale=[[0, "#fb7185"], [.5, "#fbbf24"], [1, "#34d399"]],
                        cmin=0, cmax=100, line=dict(color="#fff", width=1.5)),
            fill="tozeroy", fillcolor="rgba(167,139,250,.12)",
            customdata=m[["Subject", "Date"]].values,
            hovertemplate="Mission %{x}<br>%{customdata[0]} · %{customdata[1]}<br><b>%{y:.0f}%</b><extra></extra>",
        ))
        fig.update_yaxes(range=[0, 105], ticksuffix="%")
        fig.update_xaxes(title="mission #", dtick=1)
        show_fig(style_fig(fig, 300, "PROGRESS ORBIT"), "history")

    st.dataframe(mine[["Date", "Time", "Subject", "Topic", "Difficulty", "Correct", "Questions", "Percentage", "Grade", "XP"]]
                 .iloc[::-1], hide_index=True,
                 column_config={"Percentage": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.0f%%")})
    st.download_button("⬇️ Download my report card (Excel)", to_excel(mine[RECORD_COLUMNS], "My Records"),
                       file_name=f"{s['name']} report card.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ══════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════
init_state()
st.markdown(build_css(), unsafe_allow_html=True)
render_sidebar()
in_play = ss.student and ss.phase == "play" and ss.get("nav", NAV[0]) == NAV[0]
render_hero(compact=bool(in_play))

if not ss.student:
    render_login()
    st.stop()

page = st.radio("Navigation", NAV, horizontal=True, key="nav", label_visibility="collapsed")
st.write("")
{NAV[0]: page_mission, NAV[1]: page_flashcards, NAV[2]: page_leaderboard, NAV[3]: page_records}[page]()
