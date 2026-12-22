import os
import altair as alt
import pandas as pd
import psycopg
import streamlit as st

st.set_page_config(page_title="NordPulse · Телеметрия", layout="wide")
st.markdown("""<style>
.stApp{background:#f4f7f9;color:#142f40}
header[data-testid="stHeader"]{display:none}
.block-container{max-width:1380px;padding-top:1.5rem}
[data-testid=stMainBlockContainer] > div{gap:.65rem}
[data-testid=stMetric]{background:white;border:1px solid #dae4eb;border-radius:14px;padding:16px}
[data-testid=stMetricValue]{color:#08665f;font-weight:650}
h1,h3{letter-spacing:-.03em}
</style>""",unsafe_allow_html=True)
st.markdown("""<div style="display:flex;align-items:center;gap:10px;color:#006c61;font-size:14px;letter-spacing:1.5px;font-weight:700"><svg width="36" height="32" viewBox="0 0 36 32"><rect width="36" height="32" rx="9" fill="#006c61"/><path d="M4 17h7l4-10 6 18 4-10h7" stroke="white" stroke-width="2.4" fill="none"/></svg>NORDPULSE <span style="margin-left:auto;font-weight:500;color:#577383;letter-spacing:.4px">МОНИТОРИНГ IoT</span></div>""",unsafe_allow_html=True)
st.title("Телеметрия датчиков")
st.caption("Модель из 12 устройств   ·   Kafka  /  Quix Streams  /  PostgreSQL   ·   Обновление каждые 2 с")
db_url = os.environ["DB"]
devices = [f"NP-{i:02d}" for i in range(1,13)]
a,b,c = st.columns([2,2,2])
selected = a.selectbox("График устройства",devices)
with psycopg.connect(db_url,autocommit=True) as db:
    current = db.execute("SELECT rate FROM controls WHERE id=1").fetchone()[0]
    rates = [1,4,12]
    speed = b.selectbox("Частота на датчик, Гц",rates,index=rates.index(current))
    if speed != current:
        db.execute("UPDATE controls SET rate=%s WHERE id=1",(speed,))
    c.write("Сценарий для NP-01")
    if c.button("Вызвать перегрев на 20 с",type="primary",use_container_width=True):
        db.execute("UPDATE controls SET hot_until=now()+interval '20 seconds' WHERE id=1")
        st.toast("Команда отправлена генератору")

def frame(db,sql,params=()):
    cur = db.execute(sql,params)
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])

@st.fragment(run_every=2)
def panel():
    with psycopg.connect(db_url) as db:
        latest=frame(db,"""SELECT DISTINCT ON (device) device, temp, humidity, voltage,
          CASE WHEN recorded < now()-interval '8 seconds' THEN 'Нет связи'
               WHEN alert='' THEN 'Норма' ELSE alert END AS status,
          to_char(recorded AT TIME ZONE 'Europe/Moscow','HH24:MI:SS') AS stamp
          FROM readings WHERE recorded>now()-interval '10 minutes'
          ORDER BY device, recorded DESC""")
        workers=frame(db,"""SELECT worker,count(*) AS total FROM readings
            WHERE received>now()-interval '10 seconds' GROUP BY worker ORDER BY worker""")
        series=frame(db,"""SELECT date_trunc('second',recorded AT TIME ZONE 'Europe/Moscow') AS moment,
            avg(temp)::float AS temperature FROM readings WHERE device=%s
            AND recorded>now()-interval '5 minutes' GROUP BY 1 ORDER BY 1""",(selected,))
        alerts=frame(db,"""SELECT device, alert, max(temp) AS peak,
            to_char(max(recorded) AT TIME ZONE 'Europe/Moscow','HH24:MI:SS') AS last
            FROM readings WHERE alert<>'' AND recorded>now()-interval '10 minutes'
            GROUP BY device, alert ORDER BY max(recorded) DESC LIMIT 12""")
    live=latest[latest.status!='Нет связи']
    alarm=live[live.status!='Норма']
    x,y,z,w=st.columns(4)
    x.metric("В сети",f"{len(live)} / 12")
    y.metric("Событий/с за 10 с",f"{workers.total.sum()/10:.1f}")
    z.metric("Средняя температура",f"{live.temp.mean():.1f} °C" if len(live) else "—")
    w.metric("Датчики с тревогой",len(alarm))
    if len(alarm):
        st.error("Тревога · "+" · ".join(f"{r.device}  {r.status}  {r.temp:.1f} °C" for r in alarm.itertuples()))
    elif len(live)<12:
        st.warning("Ожидание данных. Нет свежих показаний: "+", ".join(sorted(set(devices)-set(live.device))))
    else:
        st.success("Все датчики в норме")
    left,right=st.columns([2,1])
    with left:
        st.subheader(f"{selected}  ·  температура")
        st.caption("За 5 минут, МСК   /   среднее за секунду   /   порог 30 °C")
        if not series.empty:
            line=alt.Chart(series).mark_line(color="#008879",strokeWidth=2.6,point=len(series)<3).encode(
                x=alt.X("moment:T",title=None,axis=alt.Axis(format="%H:%M:%S")),
                y=alt.Y("temperature:Q",title="°C",scale=alt.Scale(domain=[15,40])),
                tooltip=[alt.Tooltip("moment:T",format="%H:%M:%S",title="МСК"),
                         alt.Tooltip("temperature:Q",format=".1f",title="°C")])
            rule=alt.Chart(pd.DataFrame({"limit":[30]})).mark_rule(color="#e45337",strokeDash=[5,5]).encode(y="limit:Q")
            st.altair_chart((line+rule).properties(height=235),use_container_width=True)
        else:
            st.info("Нет данных за последние 5 минут")
    with right:
        st.subheader("Обработчики")
        st.caption("Записано событий за 10 с по ID контейнера")
        for row in workers.itertuples():
            st.progress(int(row.total)/int(workers.total.sum()),text=f"{row.worker}    ·    {row.total}")
        if workers.empty:
            st.caption("Нет новых записей")
        st.markdown("**Тревоги за 10 минут**")
        if alerts.empty:
            st.caption("Тревог нет")
        for row in alerts.itertuples():
            st.write(f"{row.last} · {row.device} · {row.alert} · пик {row.peak:.1f} °C")
    st.subheader("Последние показания")
    latest.columns=["Датчик","°C","Влажность, %","Напряжение, В","Статус","МСК"]
    st.dataframe(latest,hide_index=True,use_container_width=True,height=458)
panel()