"""
DA12 · Nereden katılıyoruz?  — canlı Türkiye haritası (ice-breaker)

Katılımcı linki : https://<app>.streamlit.app/?c=DA12
Sunum linki     : https://<app>.streamlit.app/?c=DA12&view=sunum
"""
import json
import uuid

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
from sqlalchemy import text

st.set_page_config(page_title="Nereden katılıyoruz?", page_icon="📍", layout="wide")

# ---------------------------------------------------------------- sabitler
GEO_URL = "https://raw.githubusercontent.com/cihadturhan/tr-geojson/master/geo/tr-cities-utf8.json"
NAME_FIX = {"Afyon": "Afyonkarahisar"}  # geojson'daki tek resmi olmayan ad
ABROAD = ["Yurt dışı · ABD", "Yurt dışı · Birleşik Krallık", "Yurt dışı · Avrupa"]
SCALE = ["#dcecf4", "#8fd0df", "#5fa8d3", "#2f7dbb", "#1f4f9c", "#08306b"]
ACCENT = "#f97316"  # seçili il çerçevesi
TR_ALPHA = "abcçdefgğhıijklmnoöprsştuüvyz"
REFRESH_PRESENTER = "3s"
REFRESH_PARTICIPANT = "6s"


def tr_key(s: str):
    s = s.replace("I", "ı").replace("İ", "i").lower()
    return [TR_ALPHA.index(ch) if ch in TR_ALPHA else 99 for ch in s]


st.markdown(
    """<style>
    #MainMenu, footer, header [data-testid="stToolbar"] {visibility:hidden}
    .block-container {padding-top:1.4rem}
    .bar {display:flex;align-items:center;gap:.6rem;margin:.25rem 0;font-size:1.05rem}
    .bar b {min-width:2.2rem;text-align:right}
    .bar i {height:.8rem;background:#1d4ed8;border-radius:4px;display:block}
    </style>""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- geojson
@st.cache_data(show_spinner="Harita yükleniyor…")
def load_geo():
    try:  # repoya tr-cities.json koyarsan GitHub'a bağımlılık kalkar
        with open("tr-cities.json", encoding="utf-8") as f:
            gj = json.load(f)
    except FileNotFoundError:
        gj = requests.get(GEO_URL, timeout=20).json()

    centers = {}
    for ft in gj["features"]:
        name = NAME_FIX.get(ft["properties"]["name"], ft["properties"]["name"])
        ft["properties"]["name"] = name
        g = ft["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        ring = max((p[0] for p in polys), key=len)  # en büyük parçanın dış halkası
        centers[name] = (
            sum(pt[0] for pt in ring) / len(ring),
            sum(pt[1] for pt in ring) / len(ring),
        )
    return gj, centers


GEO, CENTERS = load_geo()
CITIES = sorted(CENTERS, key=tr_key)
OPTIONS = CITIES + ABROAD
VALID = set(OPTIONS)

# ---------------------------------------------------------------- veritabanı (Neon)
conn = st.connection("neon", type="sql")


@st.cache_resource
def init_db():
    with conn.session as s:
        s.execute(text("""
            CREATE TABLE IF NOT EXISTS city_votes (
                cohort     text        NOT NULL,
                voter_id   text        NOT NULL,
                city       text        NOT NULL,
                updated_at timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (cohort, voter_id)
            )"""))
        s.commit()
    return True


def get_counts(cohort: str) -> dict:
    with conn.session as s:
        rows = s.execute(
            text("SELECT city, count(*) FROM city_votes WHERE cohort = :c GROUP BY city"),
            {"c": cohort},
        ).fetchall()
    return {r[0]: int(r[1]) for r in rows}


def save_vote(cohort: str, voter_id: str, city: str):
    with conn.session as s:
        s.execute(
            text("""
                INSERT INTO city_votes (cohort, voter_id, city) VALUES (:c, :v, :city)
                ON CONFLICT (cohort, voter_id)
                DO UPDATE SET city = EXCLUDED.city, updated_at = now()"""),
            {"c": cohort, "v": voter_id, "city": city},
        )
        s.commit()


def reset_cohort(cohort: str):
    with conn.session as s:
        s.execute(text("DELETE FROM city_votes WHERE cohort = :c"), {"c": cohort})
        s.commit()


init_db()


# ---------------------------------------------------------------- harita
def build_map(cnt: dict, height: int, label_size: int, selected=None):
    df = pd.DataFrame({"il": CITIES})
    df["kisi"] = df["il"].map(cnt).fillna(0).astype(int)
    top = max(3, int(df["kisi"].max()))

    fig = px.choropleth(
        df, geojson=GEO, locations="il", featureidkey="properties.name",
        color="kisi", color_continuous_scale=SCALE, range_color=(0, top),
    )
    fig.update_traces(
        marker_line_color="#ffffff", marker_line_width=0.8,
        hovertemplate="<b>%{location}</b><br>%{z} kişi<extra></extra>",
        selected=dict(marker=dict(opacity=1)),      # tıklayınca diğer iller
        unselected=dict(marker=dict(opacity=1)),    # soluklaşmasın
    )

    if selected in CENTERS:  # seçilen ili turuncu çerçeveyle vurgula
        fig.add_trace(go.Choropleth(
            geojson=GEO, locations=[selected], featureidkey="properties.name",
            z=[1], colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
            showscale=False, marker_line_color=ACCENT, marker_line_width=3.5,
            hoverinfo="skip",
        ))

    lab = df[df["kisi"] > 0]
    if len(lab):
        fig.add_trace(go.Scattergeo(
            lon=[CENTERS[c][0] for c in lab["il"]],
            lat=[CENTERS[c][1] for c in lab["il"]],
            text=lab["kisi"].astype(str),
            mode="text",
            textfont=dict(
                size=label_size, family="Inter, Arial",
                color=["#ffffff" if n > top * 0.45 else "#0b1f5c" for n in lab["kisi"]],
            ),
            hoverinfo="skip", showlegend=False,
        ))

    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=0, b=0),
        coloraxis_showscale=False, dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)", clickmode="event+select",
    )
    return fig


def bars(items, total):
    if not items:
        st.caption("Henüz kimse seçmedi.")
        return
    mx = max(n for _, n in items)
    html = "".join(
        f'<div class="bar"><b>{n}</b><i style="width:{max(4, 70 * n / mx):.0f}%"></i>'
        f'<span>{c} <small>(%{100 * n / total:.0f})</small></span></div>'
        for c, n in items
    )
    st.markdown(html, unsafe_allow_html=True)


# ---------------------------------------------------------------- parametreler
qp = st.query_params
COHORT = (qp.get("c") or "DA12")[:20]
VIEW = qp.get("view", "")

# ================================================================ SUNUM EKRANI
if VIEW == "sunum":
    st.title(f"{COHORT} · Nereden katılıyoruz?")

    @st.fragment(run_every=REFRESH_PRESENTER)
    def live():
        cnt = get_counts(COHORT)
        total = sum(cnt.values())
        tr_items = sorted(((c, n) for c, n in cnt.items() if c in CENTERS), key=lambda x: -x[1])
        ab_items = [(c.replace("Yurt dışı · ", ""), cnt.get(c, 0)) for c in ABROAD]

        left, right = st.columns([3, 1], gap="large")
        with left:
            st.plotly_chart(build_map(cnt, 620, 20), use_container_width=True,
                            config={"displayModeBar": False, "staticPlot": False})
        with right:
            st.metric("Katılımcı", total)
            st.metric("Farklı il", len(tr_items))
            st.subheader("İlk 5 şehir")
            bars(tr_items[:5], max(total, 1))
            st.subheader("Yurt dışı")
            bars([x for x in ab_items if x[1]], max(total, 1))

    live()

    with st.expander("Yönetim"):
        cnt = get_counts(COHORT)
        csv = pd.DataFrame(sorted(cnt.items(), key=lambda x: -x[1]), columns=["sehir", "kisi"])
        st.download_button("CSV indir", csv.to_csv(index=False).encode("utf-8-sig"),
                           f"{COHORT}_sehirler.csv", "text/csv")
        key = st.text_input("Admin anahtarı", type="password")
        if st.button("Bu grubun oylarını sıfırla", type="secondary"):
            if key and key == st.secrets.get("ADMIN_KEY"):
                reset_cohort(COHORT)
                st.success("Sıfırlandı.")
            else:
                st.error("Anahtar hatalı.")
    st.stop()

# ================================================================ KATILIMCI EKRANI
# Kişi kimliği: URL'de tutulur, sayfa yenilense de aynı kişi tek oy
if "vid" not in st.session_state:
    st.session_state.vid = qp.get("v") or uuid.uuid4().hex[:12]
if qp.get("v") != st.session_state.vid:
    st.query_params["v"] = st.session_state.vid

# Haritadan tıklanan il, selectbox oluşturulmadan önce aktarılır
if "_pick" in st.session_state:
    st.session_state.city = st.session_state.pop("_pick")

st.title(f"{COHORT} · Nereden katılıyoruz?")
st.write("Haritada **iline tıkla**, sonra **Kaydet**'e bas. Yurt dışındaysan aşağıdaki listeden seç.")


@st.fragment(run_every=REFRESH_PARTICIPANT)
def participant_map():
    cnt = get_counts(COHORT)
    ev = st.plotly_chart(
        build_map(cnt, 560, 14, selected=st.session_state.get("city")),
        use_container_width=True, key="map",
        on_select="rerun", selection_mode="points",
        config={"displayModeBar": False, "scrollZoom": False, "doubleClick": False},
    )
    st.caption(f"Şu ana kadar {sum(cnt.values())} kişi katıldı · harita kendini yeniliyor")
    try:
        pts = ev.selection.points if ev else []
    except AttributeError:
        pts = []
    loc = next((p.get("location") for p in pts if p.get("location") in CENTERS), None)
    if loc and loc != st.session_state.get("_last_click"):
        st.session_state._last_click = loc
        st.session_state._pick = loc
        st.rerun()


participant_map()

sel_col, btn_col = st.columns([3, 1], vertical_alignment="bottom")
with sel_col:
    city = st.selectbox("Seçimin (haritadan gelir · yurt dışı için listeden seç)", OPTIONS,
                        index=None, placeholder="Haritada iline tıkla veya buraya yaz…", key="city")
with btn_col:
    clicked = st.button("Kaydet", type="primary", use_container_width=True, disabled=city is None)

if clicked and city in VALID:
    save_vote(COHORT, st.session_state.vid, city)
    st.session_state.saved = city
    st.rerun()  # haritadaki sayı hemen güncellensin

if st.session_state.get("saved"):
    st.success(f"Kaydedildi: **{st.session_state.saved}**. Değiştirmek istersen başka ile tıklayıp tekrar kaydet.")