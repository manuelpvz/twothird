"""Guess 2/3 of the Average: a classroom experiment on Nash equilibrium.

Students open the app link. The instructor opens the same link with
?mode=instructor at the end and signs in with INSTRUCTOR_PASSWORD (set in Secrets).
"""

import io
import random
import sqlite3
import threading
import time

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

MODE = st.query_params.get("mode", "")
st.set_page_config(
    page_title="Guess 2/3 of the Average",
    layout="wide" if MODE == "instructor" else "centered",
)

CLASSES = {
    "pub": "Public Economics & Ethics",
    "env": "Environmental & Resource Economics",
    "practice": "Practice session",
}
LEVELS = ["Freshman", "Sophomore", "Junior", "Senior"]
MAJORS = [
    "Economics", "Business / Management", "Finance", "Accounting", "Marketing",
    "Environmental Studies / Science", "Natural Resources Management",
    "Political Science", "Public Administration / Policy", "Philosophy",
    "Biology / Life Sciences", "Engineering / Computer Science", "Other",
]
# Level-k bands: boundaries are geometric midpoints between 50, 33.3, 22.2, 14.8, 9.9
BANDS = [
    ("Above 66.7: can never win", 66.6667, 101),
    ("Level 0: around 50", 40.8, 66.6667),
    ("Level 1: best reply to 50, near 33", 27.2, 40.8),
    ("Level 2: near 22", 18.1, 27.2),
    ("Level 3: near 15", 12.1, 18.1),
    ("Level 4 and deeper: 1 to 12", 1.0001, 12.1),
    ("Nash equilibrium: 0 to 1", 0, 1.0001),
]
BLUE, HOT, INK = "#2b45d4", "#ff5a36", "#121417"


def secret(name, default=""):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


def fmt(v, d=2):
    s = f"{v:.{d}f}".rstrip("0").rstrip(".")
    return s if s else "0"


# ---------------------------------------------------------------- storage
@st.cache_resource
def db():
    conn = sqlite3.connect("responses.db", check_same_thread=False)
    conn.execute("CREATE TABLE IF NOT EXISTS config (k TEXT PRIMARY KEY, v TEXT)")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS responses (
            ticket TEXT, cls TEXT, round INTEGER, major TEXT, level TEXT,
            guess REAL, ts REAL, PRIMARY KEY (ticket, cls, round))"""
    )
    conn.commit()
    return conn, threading.Lock()


def q(sql, args=(), commit=False, many=False):
    conn, lock = db()
    with lock:
        cur = conn.executemany(sql, args) if many else conn.execute(sql, args)
        rows = cur.fetchall()
        if commit:
            conn.commit()
    return rows


def get_cfg():
    d = {"cls": "practice", "round": "1", "open": "0", "reveal": "0"}
    d.update(dict(q("SELECT k, v FROM config")))
    return {
        "cls": d["cls"] if d["cls"] in CLASSES else "practice",
        "round": max(1, int(d["round"])),
        "open": d["open"] == "1",
        "reveal": d["reveal"] == "1",
    }


def set_cfg(**kw):
    for k, v in kw.items():
        v = "1" if v is True else "0" if v is False else str(v)
        q("INSERT OR REPLACE INTO config VALUES (?, ?)", (k, v), commit=True)


COLS = ["ticket", "cls", "round", "major", "level", "guess", "ts"]


def responses(cls=None, rnd=None):
    sql, args = f"SELECT {', '.join(COLS)} FROM responses", ()
    if cls is not None:
        sql, args = sql + " WHERE cls = ? AND round = ?", (cls, rnd)
    return pd.DataFrame(q(sql, args), columns=COLS)


def save(ticket, cls, rnd, major, level, guess):
    q(
        "INSERT OR REPLACE INTO responses VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ticket, cls, rnd, major, level, float(guess), time.time()),
        commit=True,
    )


def my_entry(ticket, cls, rnd):
    r = q("SELECT guess FROM responses WHERE ticket = ? AND cls = ? AND round = ?", (ticket, cls, rnd))
    return r[0][0] if r else None


def new_ticket():
    a, d = "ACDEFGHJKMNPQRTUVWXY", "2346789"
    return "".join(random.choice(a if i % 2 == 0 else d) for i in range(4))


# ---------------------------------------------------------------- analysis
def stats(df):
    if df.empty:
        return None
    g = df["guess"]
    mean = g.mean()
    target = mean * 2 / 3
    dist = (g - target).abs()
    return {
        "n": len(df), "mean": mean, "target": target, "median": g.median(),
        "winners": df[dist - dist.min() < 1e-9],
        "nash": int((g <= 1).sum()), "dom": int((g > 66.6667).sum()),
    }


def hist_chart(df, s):
    edges = np.arange(0, 105, 5)
    counts = np.bincount(np.minimum((df["guess"] // 5).astype(int), 19), minlength=20)
    h = pd.DataFrame({"start": edges[:-1], "end": edges[1:], "Students": counts, "zero": 0})
    x = alt.X("start:Q", scale=alt.Scale(domain=[0, 100]), title="Guess",
              axis=alt.Axis(values=list(range(0, 101, 10))))
    bars = alt.Chart(h).mark_bar(color=BLUE, stroke="white", strokeWidth=1).encode(
        x=x, x2="end:Q", y=alt.Y("Students:Q", title="Students", axis=alt.Axis(tickMinStep=1)), y2="zero:Q",
        tooltip=[alt.Tooltip("start:Q", title="From"), alt.Tooltip("end:Q", title="To"), "Students:Q"],
    )
    lk = pd.DataFrame({"v": [50, 100 / 3, 200 / 9, 400 / 27, 0],
                       "label": ["L0 · 50", "L1 · 33", "L2 · 22", "L3 · 15", "Nash · 0"]})
    lk_rule = alt.Chart(lk).mark_rule(color="#8a90a0", strokeDash=[2, 4]).encode(x="v:Q")
    lk_text = alt.Chart(lk).mark_text(dy=-8, color="#596070", fontSize=12, align="left", dx=3).encode(
        x="v:Q", y=alt.value(0), text="label:N")
    labels = [f"Average {fmt(s['mean'], 1)}", f"Target {s['target']:.2f}"]
    m = pd.DataFrame({"v": [s["mean"], s["target"]], "label": labels})
    m_rule = alt.Chart(m).mark_rule(strokeWidth=3).encode(
        x="v:Q",
        color=alt.Color("label:N", scale=alt.Scale(domain=labels, range=[INK, HOT]),
                        legend=alt.Legend(title=None, orient="top", labelFontSize=14)),
        strokeDash=alt.StrokeDash("label:N", scale=alt.Scale(domain=labels, range=[[6, 4], [1, 0]]), legend=None),
    )
    return alt.layer(bars, lk_rule, lk_text, m_rule).properties(height=380, padding={"top": 24})


def bands_table(df):
    n = len(df)
    rows = []
    for name, lo, hi in BANDS:
        c = int(((df["guess"] >= lo) & (df["guess"] < hi)).sum())
        rows.append({"Band": name, "Students": c, "Share": f"{100 * c / n:.0f}%"})
    return pd.DataFrame(rows)


def level_table(df):
    rows = []
    for lv in LEVELS:
        g = df[df["level"] == lv]["guess"]
        if len(g):
            rows.append({"Level": lv, "n": len(g), "Mean guess": round(g.mean(), 1),
                         "Level 2 or deeper": f"{100 * (g < 27.2).mean():.0f}%"})
    return pd.DataFrame(rows)


def major_table(df):
    t = df.groupby("major")["guess"].agg(["size", "mean"]).reset_index()
    t.columns = ["Major", "n", "Mean guess"]
    t["Mean guess"] = t["Mean guess"].round(1)
    return t.sort_values(["n", "Major"], ascending=[False, True])


def history_table(src, cfg, sample):
    rows = []
    for (c, r), g in src.groupby(["cls", "round"]):
        s = stats(g)
        hide = not sample and (c, r) == (cfg["cls"], cfg["round"]) and not cfg["reveal"]
        rows.append({
            "Class": CLASSES.get(c, c), "Round": int(r), "n": s["n"],
            "Average": "hidden" if hide else round(s["mean"], 1),
            "Target": "—" if hide else round(s["target"], 2),
            "Winner": "—" if hide else fmt(s["winners"]["guess"].iloc[0]),
        })
    return pd.DataFrame(rows)


def sample_data():
    def one(shrink):
        p = random.random()
        if p < .06: g = random.uniform(67, 100)
        elif p < .2: g = random.gauss(50, 5)
        elif p < .5: g = random.gauss(33, 3)
        elif p < .75: g = random.gauss(22, 2.5)
        elif p < .85: g = random.gauss(15, 2)
        elif p < .93: g = random.uniform(2, 11)
        else: g = random.choice([0, 0, 1])
        return float(max(0, min(100, round(g * shrink))))
    rows = []
    for c, n in [("pub", 31), ("env", 28), ("practice", 26)]:
        for r in (1, 2):
            for _ in range(n):
                rows.append([new_ticket(), c, r, random.choice(MAJORS[:-1]), random.choice(LEVELS),
                             one(1 if r == 1 else .55), 0.0])
    return pd.DataFrame(rows, columns=COLS)


@st.cache_data
def qr_png(url):
    import qrcode
    buf = io.BytesIO()
    qrcode.make(url, box_size=10, border=2).save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------- student view
@st.fragment(run_every=3)
def live_status(ticket):
    cfg = get_cfg()
    state = (cfg["cls"], cfg["round"], cfg["open"], cfg["reveal"])
    if st.session_state.get("seen") is None:
        st.session_state.seen = state
    elif st.session_state.seen != state:
        st.session_state.seen = state
        st.rerun()  # round opened, closed or changed: refresh the whole page
    mine = my_entry(ticket, cfg["cls"], cfg["round"])
    label = f"**{CLASSES[cfg['cls']]} · Round {cfg['round']}**"
    if cfg["open"]:
        st.success(f"{label} is open. " + ("You can change your answer until it closes." if mine is not None else "Submit your number."))
    elif mine is not None:
        st.info(f"{label} is closed. Watch the screen for the results.")
    else:
        st.info(f"{label}: waiting for your instructor to open the round.")
    if cfg["reveal"]:
        s = stats(responses(cfg["cls"], cfg["round"]))
        if s:
            w = s["winners"].head(6)
            txt = (f"Average **{s['mean']:.2f}** × ⅔ = target **{s['target']:.2f}**  \n"
                   f"Winning number: " + ", ".join(f"**{fmt(r.guess)}** (ticket {r.ticket})" for r in w.itertuples()))
            if mine is not None:
                txt += f"  \nYou chose {fmt(mine)}, {abs(mine - s['target']):.2f} away from the target."
                if ticket in set(w["ticket"]):
                    txt += " **You won this round!**"
            st.warning(txt)


def student_page():
    t = st.query_params.get("t", "")
    if len(t) != 4:
        t = new_ticket()
        st.query_params["t"] = t  # keeps the same ticket if the student refreshes
    st.title("Guess ⅔ of the average")
    st.write("Choose any number from 0 to 100. When the round closes, the class average is "
             "multiplied by ⅔. **The number closest to that target wins.**")
    live_status(t)

    cfg = get_cfg()
    key = (cfg["cls"], cfg["round"])
    if st.session_state.get("key") != key:
        st.session_state.key, st.session_state.editing = key, False
    mine = my_entry(t, *key)

    if mine is not None and not st.session_state.editing:
        with st.container(border=True):
            st.caption("Your number")
            st.markdown(f"<div style='font-size:64px;font-weight:800;color:{BLUE};line-height:1'>{fmt(mine)}</div>",
                        unsafe_allow_html=True)
            st.markdown(f"Ticket **`{t}`**: keep this code. The winner is announced by ticket, not by name.")
            if cfg["open"] and st.button("Change my answer"):
                st.session_state.editing = True
                st.rerun()
    else:
        off = not cfg["open"]
        saved_major = st.session_state.get("saved_major")
        saved_level = st.session_state.get("saved_level")
        with st.form("guess_form"):
            guess = st.number_input("Your number (0 to 100, decimals allowed)", min_value=0.0, max_value=100.0,
                                    value=None, step=1.0, placeholder="Type a number", disabled=off)
            major = st.selectbox("Major", MAJORS, index=MAJORS.index(saved_major) if saved_major in MAJORS else None,
                                 placeholder="Choose your major", disabled=off)
            other = st.text_input("If you chose Other, type your major", value=st.session_state.get("saved_other", ""),
                                  max_chars=60, disabled=off)
            level = st.radio("Class level", LEVELS, index=LEVELS.index(saved_level) if saved_level in LEVELS else None,
                             horizontal=True, disabled=off)
            sent = st.form_submit_button("Submit my number", type="primary", width="stretch", disabled=off)
        if sent:
            m = other.strip() if major == "Other" else major
            if guess is None:
                st.error("Enter a number from 0 to 100.")
            elif not m:
                st.error("Choose your major (or type it if you chose Other).")
            elif level is None:
                st.error("Choose your class level.")
            else:
                now = get_cfg()
                if not now["open"] or (now["cls"], now["round"]) != key:
                    st.error("This round just closed, so your number wasn't recorded.")
                else:
                    save(t, key[0], key[1], m[:60], level, round(guess, 2))
                    st.session_state.update(saved_major=major, saved_other=other, saved_level=level, editing=False)
                    st.rerun()
    st.caption("No names are collected: only your major, class level and number.")


# ---------------------------------------------------------------- instructor view
@st.fragment(run_every=2)
def board(sample, url):
    cfg = get_cfg()
    src = st.session_state.sample_df if sample else responses()
    df = src[(src["cls"] == cfg["cls"]) & (src["round"] == cfg["round"])]
    st.subheader(f"{CLASSES[cfg['cls']]} · Round {cfg['round']}")
    if sample:
        st.caption("Sample data: made-up responses for previewing the board. Nothing here is saved.")
    else:
        st.caption(("Submissions are OPEN. " if cfg["open"] else "Submissions are closed. ")
                   + ("Results are revealed." if cfg["reveal"] else "Results are hidden from the screen."))
    s = stats(df)
    if not (sample or cfg["reveal"]) or s is None:
        c1, c2 = st.columns([2, 1])
        c1.markdown(f"<div style='font-size:160px;font-weight:800;color:{BLUE};line-height:1'>{len(df)}</div>"
                    "<div style='font-size:22px;font-weight:600'>responses so far</div>", unsafe_allow_html=True)
        if url and cfg["open"]:
            c2.image(qr_png(url), caption=url, width=260)
    else:
        w = s["winners"]
        k = st.columns(5)
        k[0].metric("Responses", s["n"], border=True)
        k[1].metric("Class average", f"{s['mean']:.2f}", border=True)
        k[2].metric("Target: ⅔ × average", f"{s['target']:.2f}", border=True)
        k[3].metric("Winning number" + ("s" if len(w) > 1 else ""), " · ".join(fmt(g) for g in w["guess"].head(3)), border=True)
        k[4].metric("Chose 0 or 1 (Nash)", f"{s['nash']} ({100 * s['nash'] / s['n']:.0f}%)", border=True)
        st.caption("Winner: " + " | ".join(f"ticket {r.ticket}, {r.level}, {r.major}" for r in w.head(3).itertuples())
                   + f" · Median {fmt(s['median'], 1)} · {s['dom']} chose above 66.7")
        st.altair_chart(hist_chart(df, s), width="stretch")
        c1, c2 = st.columns(2)
        c1.markdown("##### Depth of reasoning")
        c1.dataframe(bands_table(df), hide_index=True)
        c2.markdown("##### By class level")
        c2.dataframe(level_table(df), hide_index=True)
        c3, c4 = st.columns(2)
        c3.markdown("##### By major")
        c3.dataframe(major_table(df), hide_index=True)
    if not src.empty:
        (c4 if s is not None and (sample or cfg["reveal"]) else st).markdown("##### All sessions and rounds")
        (c4 if s is not None and (sample or cfg["reveal"]) else st).dataframe(history_table(src, cfg, sample), hide_index=True)


def instructor_page():
    pw = secret("INSTRUCTOR_PASSWORD")
    if not pw:
        st.error("Set INSTRUCTOR_PASSWORD in the app's Secrets before using the instructor board (see README).")
        return
    if not st.session_state.get("authed"):
        st.title("Instructor board")
        with st.form("login"):
            p = st.text_input("Instructor password", type="password")
            ok = st.form_submit_button("Enter", type="primary")
        if ok and p == pw:
            st.session_state.authed = True
            st.rerun()
        elif ok:
            st.error("Wrong password.")
        return

    cfg = get_cfg()
    with st.sidebar:
        st.header("Round controls")
        keys = list(CLASSES)
        cls = st.selectbox("Class session", keys, index=keys.index(cfg["cls"]), format_func=CLASSES.get)
        if cls != cfg["cls"]:
            set_cfg(cls=cls, round=1, open=False, reveal=False)
            st.rerun()
        a, b, c = st.columns([1, 2, 1])
        if a.button("−", disabled=cfg["round"] <= 1, width="stretch"):
            set_cfg(round=cfg["round"] - 1, open=False, reveal=False)
            st.rerun()
        b.markdown(f"<div style='text-align:center;font-size:22px;font-weight:700'>Round {cfg['round']}</div>",
                   unsafe_allow_html=True)
        if c.button("+", width="stretch"):
            set_cfg(round=cfg["round"] + 1, open=False, reveal=False)
            st.rerun()
        if st.button("Close submissions" if cfg["open"] else "Open submissions",
                     type="primary" if not cfg["open"] else "secondary", width="stretch"):
            set_cfg(open=not cfg["open"], reveal=False if not cfg["open"] else cfg["reveal"])
            st.rerun()
        if st.button("Hide results" if cfg["reveal"] else "Reveal results", width="stretch"):
            set_cfg(reveal=not cfg["reveal"], open=False)
            st.rerun()
        st.divider()
        url = st.text_input("Student link (shows a QR code while open)", value=secret("APP_URL"))
        sample = st.toggle("Preview with sample data")
        if sample and "sample_df" not in st.session_state:
            st.session_state.sample_df = sample_data()

    board(sample, url.strip())

    with st.expander("Data tools: download, restore, clear"):
        allr = responses()
        st.download_button("Download all responses (CSV)", allr.drop(columns="ts").to_csv(index=False),
                           file_name="two_thirds_responses.csv", mime="text/csv")
        st.caption("Download after each class. Streamlit Community Cloud resets the app's storage "
                   "whenever the app restarts or is redeployed.")
        up = st.file_uploader("Restore responses from a downloaded CSV", type="csv")
        if up is not None and st.button("Import this file"):
            d = pd.read_csv(up)
            need = {"cls", "round", "major", "level", "guess"}
            if not need.issubset(d.columns):
                st.error("The file needs columns: cls, round, major, level, guess (ticket optional).")
            else:
                if "ticket" not in d.columns:
                    d["ticket"] = [new_ticket() for _ in range(len(d))]
                d = d[d["guess"].between(0, 100)]
                q("INSERT OR REPLACE INTO responses VALUES (?, ?, ?, ?, ?, ?, ?)",
                  [(str(r.ticket), str(r.cls), int(r.round), str(r.major), str(r.level), float(r.guess), time.time())
                   for r in d.itertuples()], commit=True, many=True)
                st.success(f"Imported {len(d)} responses.")
        st.divider()
        sure = st.checkbox(f"Yes, delete all responses for {CLASSES[cfg['cls']]}, Round {cfg['round']}")
        if st.button("Clear this round", disabled=not sure):
            q("DELETE FROM responses WHERE cls = ? AND round = ?", (cfg["cls"], cfg["round"]), commit=True)
            set_cfg(reveal=False)
            st.success("Cleared.")
            st.rerun()


if MODE == "instructor":
    instructor_page()
else:
    student_page()
