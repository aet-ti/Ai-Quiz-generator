"""
AI Quiz Generator — Streamlit + Groq
Run:  streamlit run app.py
"""

import json
import os

import streamlit as st
from groq import Groq

# ──────────────────────────────────────────────────────────────
# Page config
# ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="QuizCraft AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Models available on Groq's FREE plan (Dec 2026)
# Free limits: ~30 requests/min, 1,000 requests/day, 8,000 tokens/min
MODELS = {
    "GPT-OSS 120B (best quality)": "openai/gpt-oss-120b",
    "GPT-OSS 20B (fastest)": "openai/gpt-oss-20b",
    "Qwen 3.8 27B (great for multilingual)": "qwen/qwen3.8-27b",
}

MAX_SOURCE_CHARS = 6000  # keeps each request inside the free 8K tokens/min limit

# ──────────────────────────────────────────────────────────────
# Custom CSS
# ──────────────────────────────────────────────────────────────
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea {
    font-family: 'Plus Jakarta Sans', sans-serif !important;
}

.stApp {
    background:
        radial-gradient(circle at 10% 0%, rgba(124, 58, 237, 0.18), transparent 40%),
        radial-gradient(circle at 90% 10%, rgba(14, 165, 233, 0.15), transparent 40%),
        #0b0f1a;
    color: #e5e7eb;
}

[data-testid="stSidebar"] {
    background: #111827;
    border-right: 1px solid rgba(255,255,255,0.06);
}

#MainMenu, footer, header {visibility: hidden;}

/* Hero */
.hero {
    text-align: center;
    padding: 2.2rem 1rem 1.4rem;
}
.hero h1 {
    font-size: 3rem;
    font-weight: 800;
    margin: 0;
    background: linear-gradient(90deg, #a78bfa, #38bdf8, #34d399);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    letter-spacing: -1px;
}
.hero p {
    color: #9ca3af;
    font-size: 1.1rem;
    margin-top: .5rem;
}

/* Cards */
.card {
    background: rgba(17, 24, 39, 0.75);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 18px;
    padding: 1.4rem 1.6rem;
    margin-bottom: 1.1rem;
    backdrop-filter: blur(8px);
    box-shadow: 0 10px 30px rgba(0,0,0,0.25);
}
.q-number {
    display: inline-block;
    background: linear-gradient(90deg, #7c3aed, #0ea5e9);
    color: white;
    font-weight: 700;
    font-size: .8rem;
    padding: .25rem .75rem;
    border-radius: 999px;
    margin-bottom: .6rem;
}
.q-text {
    font-size: 1.15rem;
    font-weight: 600;
    color: #f9fafb;
    line-height: 1.5;
}

/* Results */
.score-box {
    text-align: center;
    padding: 2rem;
    border-radius: 22px;
    background: linear-gradient(135deg, rgba(124,58,237,0.25), rgba(14,165,233,0.2));
    border: 1px solid rgba(255,255,255,0.1);
    margin-bottom: 1.5rem;
}
.score-big {
    font-size: 4rem;
    font-weight: 800;
    color: #fff;
    line-height: 1;
}
.score-label { color: #cbd5e1; font-size: 1.1rem; margin-top: .5rem; }

.correct {
    border-left: 5px solid #22c55e;
    background: rgba(34,197,94,0.08);
}
.wrong {
    border-left: 5px solid #ef4444;
    background: rgba(239,68,68,0.08);
}
.ans-line { margin-top: .6rem; font-size: .98rem; }
.explain {
    margin-top: .7rem;
    color: #cbd5e1;
    font-size: .93rem;
    padding: .7rem .9rem;
    background: rgba(255,255,255,0.04);
    border-radius: 10px;
}

/* Buttons */
.stButton > button, .stDownloadButton > button {
    background: linear-gradient(90deg, #7c3aed, #0ea5e9);
    color: white;
    border: none;
    border-radius: 12px;
    padding: .7rem 1.4rem;
    font-weight: 700;
    transition: transform .15s ease, box-shadow .15s ease;
    width: 100%;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(124,58,237,0.4);
    color: white;
}

/* Inputs */
.stTextInput input, .stTextArea textarea {
    background: #111827 !important;
    border-radius: 12px !important;
    border: 1px solid rgba(255,255,255,0.12) !important;
    color: #f3f4f6 !important;
}
div[role="radiogroup"] label {
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 10px;
    padding: .55rem .8rem;
    margin-bottom: .35rem;
    width: 100%;
    transition: background .15s;
}
div[role="radiogroup"] label:hover { background: rgba(124,58,237,0.15); }

.stProgress > div > div > div > div {
    background: linear-gradient(90deg, #7c3aed, #0ea5e9);
}
</style>
""",
    unsafe_allow_html=True,
)

# ──────────────────────────────────────────────────────────────
# Session state
# ──────────────────────────────────────────────────────────────
defaults = {"quiz": None, "answers": {}, "submitted": False, "meta": {}}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


def reset_quiz():
    for key in [k for k in st.session_state.keys() if str(k).startswith("q_")]:
        del st.session_state[key]
    st.session_state.quiz = None
    st.session_state.answers = {}
    st.session_state.submitted = False
    st.session_state.meta = {}


# ──────────────────────────────────────────────────────────────
# Groq quiz generation
# ──────────────────────────────────────────────────────────────
def get_api_key(sidebar_key: str) -> str | None:
    if sidebar_key:
        return sidebar_key
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return os.environ.get("GROQ_API_KEY")


def build_prompt(source: str, n: int, difficulty: str, qtype: str, language: str) -> str:
    type_rule = {
        "Multiple Choice": 'Every question must be type "mcq" with exactly 4 options.',
        "True / False": 'Every question must be type "tf" with options exactly ["True", "False"].',
        "Mixed": 'Mix "mcq" questions (exactly 4 options) and "tf" questions (options ["True", "False"]).',
    }[qtype]

    return f"""Create a quiz of exactly {n} questions based on the following:

\"\"\"{source}\"\"\"

Rules:
- Difficulty: {difficulty}.
- {type_rule}
- Write everything in {language}.
- "answer" must be copied EXACTLY from one of the "options".
- Each question needs a short "explanation" (1-2 sentences) of why the answer is correct.
- Questions must be factually accurate, clear and non-repetitive.

Return ONLY valid JSON in this exact shape:
{{
  "title": "short quiz title",
  "questions": [
    {{
      "type": "mcq",
      "question": "...",
      "options": ["...", "...", "...", "..."],
      "answer": "...",
      "explanation": "..."
    }}
  ]
}}"""


def generate_quiz(api_key, model, source, n, difficulty, qtype, language, temperature):
    client = Groq(api_key=api_key)
    params = dict(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "You are an expert teacher who writes high-quality quizzes. "
                "You always respond with valid JSON only.",
            },
            {"role": "user", "content": build_prompt(source, n, difficulty, qtype, language)},
        ],
        temperature=temperature,
        max_tokens=4000,
        response_format={"type": "json_object"},
    )
    # GPT-OSS models "think" before answering; keep thinking short so tokens go to the quiz
    if model.startswith("openai/gpt-oss"):
        params["reasoning_effort"] = "low"

    resp = client.chat.completions.create(**params)
    content = resp.choices[0].message.content or ""
    # Some models wrap output in <think> tags or code fences — strip to the JSON object
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        raise json.JSONDecodeError("No JSON found", content, 0)
    data = json.loads(content[start : end + 1])

    # Validate & clean
    clean = []
    for q in data.get("questions", []):
        opts = [str(o).strip() for o in q.get("options", []) if str(o).strip()]
        ans = str(q.get("answer", "")).strip()
        if not q.get("question") or len(opts) < 2:
            continue
        if ans not in opts:  # try case-insensitive match
            match = next((o for o in opts if o.lower() == ans.lower()), None)
            if not match:
                continue
            ans = match
        clean.append(
            {
                "question": q["question"].strip(),
                "options": opts,
                "answer": ans,
                "explanation": q.get("explanation", "").strip(),
            }
        )
    if not clean:
        raise ValueError("The model returned no valid questions. Please try again.")
    return {"title": data.get("title", "Your Quiz"), "questions": clean[:n]}


# ──────────────────────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ Settings")

    sidebar_key = st.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Free key at console.groq.com/keys. You can also set GROQ_API_KEY as an env variable.",
    )

    model_label = st.selectbox("Model", list(MODELS.keys()))
    difficulty = st.select_slider("Difficulty", ["Easy", "Medium", "Hard"], value="Medium")
    qtype = st.radio("Question type", ["Multiple Choice", "True / False", "Mixed"])
    num_q = st.slider("Number of questions", 3, 15, 5)
    language = st.selectbox(
        "Language", ["English", "Urdu", "Hindi", "Arabic", "Spanish", "French", "German"]
    )
    temperature = st.slider("Creativity", 0.0, 1.0, 0.5, 0.1)

    st.markdown("---")
    if st.button("🔄 New Quiz"):
        reset_quiz()
        st.rerun()

    st.caption("Powered by Groq ⚡ · free-tier models only")

# ──────────────────────────────────────────────────────────────
# Hero
# ──────────────────────────────────────────────────────────────
st.markdown(
    """
<div class="hero">
  <h1>🧠 QuizCraft AI</h1>
  <p>Turn any topic or text into an interactive quiz in seconds</p>
</div>
""",
    unsafe_allow_html=True,
)

left, center, right = st.columns([1, 3, 1])

with center:
    # ──────────────── Input screen ────────────────
    if st.session_state.quiz is None:
        tab1, tab2 = st.tabs(["💡 From a Topic", "📄 From Your Notes"])
        with tab1:
            topic = st.text_input(
                "What should the quiz be about?",
                placeholder="e.g. Photosynthesis, World War II, Python lists, Mughal Empire...",
            )
        with tab2:
            notes = st.text_area(
                "Paste your notes, an article or a chapter",
                height=220,
                placeholder="Paste text here and the quiz will be based only on it...",
            )

        st.write("")
        if st.button("✨ Generate Quiz"):
            source = (notes or "").strip() or (topic or "").strip()
            api_key = get_api_key(sidebar_key)

            if not api_key:
                st.error("🔑 Please add your Groq API key in the sidebar.")
            elif not source:
                st.warning("Please enter a topic or paste some text.")
            else:
                if len(source) > MAX_SOURCE_CHARS:
                    source = source[:MAX_SOURCE_CHARS]
                    st.info(
                        f"Text was long, so only the first {MAX_SOURCE_CHARS:,} characters "
                        "were used (to stay within Groq's free limits)."
                    )
                with st.spinner("Crafting your quiz..."):
                    try:
                        quiz = generate_quiz(
                            api_key,
                            MODELS[model_label],
                            source,
                            num_q,
                            difficulty,
                            qtype,
                            language,
                            temperature,
                        )
                        reset_quiz()
                        st.session_state.quiz = quiz
                        st.session_state.meta = {
                            "difficulty": difficulty,
                            "model": model_label,
                        }
                        st.rerun()
                    except json.JSONDecodeError:
                        st.error("The AI response wasn't valid JSON. Please try again.")
                    except Exception as e:
                        err = str(e)
                        if "429" in err or "rate_limit" in err.lower():
                            st.error(
                                "⏳ Groq free-tier limit reached. Wait a minute and try again, "
                                "or use fewer questions / shorter text."
                            )
                        elif "401" in err or "invalid_api_key" in err.lower():
                            st.error("🔑 Your Groq API key is invalid. Please check it.")
                        elif "model" in err.lower() and ("not found" in err.lower() or "decommission" in err.lower()):
                            st.error("This model isn't available on your plan anymore. Pick another model in the sidebar.")
                        else:
                            st.error(f"Something went wrong: {err}")

        # Feature strip
        st.write("")
        c1, c2, c3 = st.columns(3)
        for col, icon, title, desc in [
            (c1, "⚡", "Lightning fast", "Groq generates quizzes in seconds"),
            (c2, "🎯", "Smart feedback", "Explanations for every answer"),
            (c3, "🌍", "Multilingual", "Quizzes in your language"),
        ]:
            col.markdown(
                f"""<div class="card" style="text-align:center">
                <div style="font-size:2rem">{icon}</div>
                <div style="font-weight:700;margin-top:.3rem">{title}</div>
                <div style="color:#9ca3af;font-size:.9rem">{desc}</div></div>""",
                unsafe_allow_html=True,
            )

    # ──────────────── Quiz screen ────────────────
    elif not st.session_state.submitted:
        quiz = st.session_state.quiz
        qs = quiz["questions"]

        st.markdown(f"### 📝 {quiz['title']}")
        answered = sum(1 for i in range(len(qs)) if st.session_state.get(f"q_{i}") is not None)
        st.progress(answered / len(qs), text=f"{answered} of {len(qs)} answered")
        st.write("")

        for i, q in enumerate(qs):
            st.markdown(
                f"""<div class="card"><span class="q-number">Question {i + 1}</span>
                <div class="q-text">{q['question']}</div></div>""",
                unsafe_allow_html=True,
            )
            st.radio(
                f"Answer {i + 1}",
                q["options"],
                index=None,
                key=f"q_{i}",
                label_visibility="collapsed",
            )
            st.write("")

        if st.button("✅ Submit Quiz"):
            unanswered = [i + 1 for i in range(len(qs)) if st.session_state.get(f"q_{i}") is None]
            if unanswered:
                st.warning(f"Please answer question(s): {', '.join(map(str, unanswered))}")
            else:
                st.session_state.answers = {i: st.session_state[f"q_{i}"] for i in range(len(qs))}
                st.session_state.submitted = True
                st.rerun()

    # ──────────────── Results screen ────────────────
    else:
        quiz = st.session_state.quiz
        qs = quiz["questions"]
        answers = st.session_state.answers
        score = sum(1 for i, q in enumerate(qs) if answers.get(i) == q["answer"])
        pct = round(score / len(qs) * 100)

        if pct >= 90:
            msg = "🏆 Outstanding! You nailed it."
        elif pct >= 70:
            msg = "🎉 Great job! Solid understanding."
        elif pct >= 50:
            msg = "👍 Not bad! Review the explanations below."
        else:
            msg = "📚 Keep practicing, you'll get there!"

        if pct >= 70:
            st.balloons()

        st.markdown(
            f"""<div class="score-box">
            <div class="score-big">{score}/{len(qs)}</div>
            <div class="score-label">{pct}% · {msg}</div></div>""",
            unsafe_allow_html=True,
        )

        st.markdown("### 🔍 Review")
        for i, q in enumerate(qs):
            user = answers.get(i)
            ok = user == q["answer"]
            cls = "correct" if ok else "wrong"
            icon = "✅" if ok else "❌"
            your_line = (
                f'<div class="ans-line">Your answer: <b>{user}</b></div>'
                if ok
                else f'<div class="ans-line">Your answer: <b style="color:#f87171">{user}</b><br>'
                f'Correct answer: <b style="color:#4ade80">{q["answer"]}</b></div>'
            )
            explain = (
                f'<div class="explain">💡 {q["explanation"]}</div>' if q["explanation"] else ""
            )
            st.markdown(
                f"""<div class="card {cls}">
                <span class="q-number">{icon} Question {i + 1}</span>
                <div class="q-text">{q['question']}</div>
                {your_line}{explain}</div>""",
                unsafe_allow_html=True,
            )

        # Downloadable results
        report = [f"{quiz['title']}\nScore: {score}/{len(qs)} ({pct}%)\n"]
        for i, q in enumerate(qs):
            report.append(
                f"\nQ{i + 1}. {q['question']}\n"
                + "\n".join(f"   - {o}" for o in q["options"])
                + f"\nYour answer: {answers.get(i)}\nCorrect: {q['answer']}\n"
                f"Why: {q['explanation']}\n"
            )

        b1, b2 = st.columns(2)
        with b1:
            st.download_button(
                "⬇️ Download Results",
                data="".join(report),
                file_name="quiz_results.txt",
                mime="text/plain",
            )
        with b2:
            if st.button("🔁 Retake / New Quiz"):
                for i in range(len(qs)):
                    st.session_state.pop(f"q_{i}", None)
                reset_quiz()
                st.rerun()
