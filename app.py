
import streamlit as st
import pandas as pd
import numpy as np
import sqlite3, io, json, hashlib
from datetime import datetime
import plotly.express as px
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

st.set_page_config(page_title="Sales Intelligence Platform", page_icon="📊", layout="wide")
DB="sales_intelligence.db"

def conn():
    return sqlite3.connect(DB, check_same_thread=False)

def init_db():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, customer TEXT, channel TEXT,
            product TEXT, category TEXT, sku TEXT, quantity REAL, revenue REAL, target REAL,
            salesperson TEXT, import_batch TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY, password_hash TEXT, role TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, action TEXT, created_at TEXT)""")
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]==0:
            c.execute("INSERT INTO users VALUES (?,?,?)",("admin",hashlib.sha256(b"ChangeMe123!").hexdigest(),"Administrator"))
            c.execute("INSERT INTO users VALUES (?,?,?)",("manager",hashlib.sha256(b"ChangeMe123!").hexdigest(),"Sales Manager"))

def log(action):
    with conn() as c:
        c.execute("INSERT INTO audit(username,action,created_at) VALUES(?,?,?)",
                  (st.session_state.get("user","unknown"),action,datetime.now().isoformat(timespec="seconds")))

def load_data():
    with conn() as c:
        return pd.read_sql_query("SELECT * FROM sales",c,parse_dates=["date"])

def save_df(df):
    required=["date","customer","channel","product","category","sku","quantity","revenue"]
    missing=[x for x in required if x not in df.columns]
    if missing: raise ValueError("Kolom wajib belum ada: "+", ".join(missing))
    x=df.copy()
    x["date"]=pd.to_datetime(x["date"],errors="coerce")
    x=x.dropna(subset=["date"])
    for col in ["quantity","revenue","target"]:
        if col not in x: x[col]=0
        x[col]=pd.to_numeric(x[col],errors="coerce").fillna(0)
    for col in ["customer","channel","product","category","sku","salesperson"]:
        if col not in x: x[col]=""
        x[col]=x[col].fillna("").astype(str)
    x["import_batch"]=datetime.now().strftime("%Y%m%d%H%M%S")
    x=x[["date","customer","channel","product","category","sku","quantity","revenue","target","salesperson","import_batch"]]
    x["date"]=x["date"].dt.strftime("%Y-%m-%d")
    with conn() as c:
        x.to_sql("sales",c,if_exists="append",index=False)
    log(f"Import {len(x)} baris")
    return len(x)

init_db()
if "user" not in st.session_state:
    st.title("📊 Sales Intelligence Platform")
    st.caption("Enterprise Sales Analytics & Forecasting")
    with st.form("login"):
        u=st.text_input("Username")
        p=st.text_input("Password",type="password")
        ok=st.form_submit_button("Login",use_container_width=True)
    if ok:
        with conn() as c: row=c.execute("SELECT password_hash,role FROM users WHERE username=?",(u,)).fetchone()
        if row and hashlib.sha256(p.encode()).hexdigest()==row[0]:
            st.session_state.user=u; st.session_state.role=row[1]; st.rerun()
        else: st.error("Username atau password salah.")
    st.info("Akun awal: admin / ChangeMe123! — segera ganti password sebelum digunakan tim.")
    st.stop()

st.sidebar.title("📊 Sales Intelligence")
st.sidebar.caption(f"{st.session_state.user} · {st.session_state.role}")
if st.sidebar.button("Logout"):
    del st.session_state["user"]; del st.session_state["role"]; st.rerun()

pages=["Executive Dashboard","Sales Data","Forecasting","Customer & Pareto","Product & SKU","Channel Analysis","Seasonality","Target Planning","What-If Simulator","AI Sales Insights","Reports","Team & Audit"]
page=st.sidebar.radio("NAVIGATION",pages)
df=load_data()
st.title(page)
st.caption("Data tersimpan di database SQLite lokal. Untuk deployment tim, gunakan PostgreSQL/Supabase dan hosting server.")

if page=="Executive Dashboard":
    if df.empty:
        st.info("Belum ada data. Buka Sales Data untuk mengimpor file Excel atau CSV.")
    else:
        df["month"]=df.date.dt.to_period("M").astype(str)
        rev=df.revenue.sum(); qty=df.quantity.sum(); cust=df.customer.nunique(); sku=df.sku.nunique()
        monthly=df.groupby("month",as_index=False).revenue.sum()
        growth=(monthly.revenue.iloc[-1]/monthly.revenue.iloc[-2]-1)*100 if len(monthly)>1 and monthly.revenue.iloc[-2] else 0
        a,b,c,d=st.columns(4)
        a.metric("Total Revenue",f"Rp{rev:,.0f}")
        b.metric("Sales Volume",f"{qty:,.0f}")
        c.metric("Active Customers",cust)
        d.metric("Active SKU",sku)
        e,f,g,h=st.columns(4)
        e.metric("Average Monthly Sales",f"Rp{monthly.revenue.mean():,.0f}")
        f.metric("Latest MoM Growth",f"{growth:.1f}%")
        fcol=st.multiselect("Channel filter",sorted(df.channel.unique()),default=list(df.channel.unique()))
        view=df[df.channel.isin(fcol)]
        monthly=view.assign(month=view.date.dt.to_period("M").astype(str)).groupby("month",as_index=False).revenue.sum()
        st.plotly_chart(px.line(monthly,x="month",y="revenue",markers=True,title="Monthly Revenue Trend"),use_container_width=True)
        l,r=st.columns(2)
        l.plotly_chart(px.bar(view.groupby("channel",as_index=False).revenue.sum(),x="channel",y="revenue",title="Revenue by Channel"),use_container_width=True)
        r.plotly_chart(px.bar(view.groupby("category",as_index=False).revenue.sum(),x="category",y="revenue",title="Revenue by Category"),use_container_width=True)

elif page=="Sales Data":
    st.subheader("Import transaksi")
    st.write("Kolom minimal: date, customer, channel, product, category, sku, quantity, revenue. Opsional: target, salesperson.")
    sample=pd.DataFrame([{"date":"2026-01-01","customer":"Customer A","channel":"Modern Trade","product":"Milkis Original","category":"Beverage","sku":"MK250","quantity":100,"revenue":1000000,"target":1200000,"salesperson":"Restu"}])
    st.download_button("Download template Excel",sample.to_csv(index=False).encode(), "sales_template.csv","text/csv")
    up=st.file_uploader("Upload Excel atau CSV",type=["xlsx","xls","csv"])
    if up:
        raw=pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
        st.write("Preview data",raw.head(10))
        if st.button("Import data ke database"):
            try: st.success(f"Berhasil mengimpor {save_df(raw)} baris.")
            except Exception as e: st.error(str(e))
    st.divider()
    st.subheader("Data tersimpan")
    if not df.empty:
        st.dataframe(df.drop(columns=["import_batch"],errors="ignore"),use_container_width=True)
        st.download_button("Export seluruh data CSV",df.to_csv(index=False).encode(),"sales_export.csv","text/csv")
        ids=st.text_input("ID transaksi untuk dihapus (pisahkan koma)")
        if st.button("Hapus transaksi terpilih") and ids:
            if st.session_state.role=="Administrator":
                vals=[int(x.strip()) for x in ids.split(",") if x.strip().isdigit()]
                with conn() as c: c.executemany("DELETE FROM sales WHERE id=?",[(v,) for v in vals])
                log("Delete transaksi "+ids); st.rerun()
            else: st.error("Hanya Administrator yang dapat menghapus data.")

elif page=="Forecasting":
    if df.empty: st.info("Import data historis terlebih dahulu.")
    else:
        monthly=df.set_index("date").resample("MS").revenue.sum().asfreq("MS",fill_value=0)
        horizon=st.slider("Horizon forecast (bulan)",3,24,12)
        method=st.selectbox("Metode",["Seasonal Naive","Moving Average","Linear Regression"])
        vals=monthly.values.astype(float); n=len(vals)
        if n<3: st.warning("Minimal 3 bulan data untuk membuat baseline forecast.")
        else:
            if method=="Seasonal Naive":
                fc=np.array([vals[max(0,n-12+(i%12))] for i in range(horizon)]) if n>=12 else np.repeat(vals[-1],horizon)
            elif method=="Moving Average":
                avg=np.mean(vals[-min(3,n):]); fc=np.repeat(avg,horizon)
            else:
                X=np.arange(n).reshape(-1,1); model=LinearRegression().fit(X,vals)
                fc=model.predict(np.arange(n,n+horizon).reshape(-1,1))
            future=pd.date_range(monthly.index[-1]+pd.offsets.MonthBegin(1),periods=horizon,freq="MS")
            out=pd.DataFrame({"Month":future.strftime("%Y-%m"),"Forecast Revenue":np.maximum(fc,0)})
            st.metric("Total Forecast",f"Rp{out['Forecast Revenue'].sum():,.0f}")
            st.dataframe(out.style.format({"Forecast Revenue":"Rp{:,.0f}"}),use_container_width=True)
            hist=pd.DataFrame({"Month":monthly.index,"Revenue":vals})
            chart=pd.concat([hist.rename(columns={"Month":"Date","Revenue":"Value"}).assign(Type="Actual"),
                             pd.DataFrame({"Date":future,"Value":np.maximum(fc,0),"Type":"Forecast"})])
            st.plotly_chart(px.line(chart,x="Date",y="Value",color="Type",markers=True,title="Historical vs Forecast"),use_container_width=True)
            st.caption("Catatan: baseline forecast ini belum mengestimasi prediction interval. Seasonal Naive memerlukan idealnya 24–36 bulan untuk menguji seasonality secara memadai.")

elif page=="Customer & Pareto":
    if df.empty: st.info("Belum ada data.")
    else:
        x=df.groupby("customer",as_index=False).revenue.sum().sort_values("revenue",ascending=False)
        x["Contribution %"]=x.revenue/x.revenue.sum()*100
        x["Cumulative %"]=x["Contribution %"].cumsum()
        st.plotly_chart(px.bar(x,x="customer",y="revenue",title="Customer Revenue Ranking"),use_container_width=True)
        st.dataframe(x.style.format({"revenue":"Rp{:,.0f}","Contribution %":"{:.2f}%","Cumulative %":"{:.2f}%"}),use_container_width=True)

elif page=="Product & SKU":
    if df.empty: st.info("Belum ada data.")
    else:
        x=df.groupby(["product","sku","category"],as_index=False).agg(revenue=("revenue","sum"),quantity=("quantity","sum")).sort_values("revenue",ascending=False)
        st.plotly_chart(px.bar(x.head(15),x="product",y="revenue",title="Top Products by Revenue"),use_container_width=True)
        st.dataframe(x,use_container_width=True)

elif page=="Channel Analysis":
    if df.empty: st.info("Belum ada data.")
    else:
        x=df.groupby("channel",as_index=False).agg(revenue=("revenue","sum"),quantity=("quantity","sum"))
        st.plotly_chart(px.pie(x,names="channel",values="revenue",title="Channel Revenue Contribution"),use_container_width=True)
        st.dataframe(x,use_container_width=True)

elif page=="Seasonality":
    if df.empty: st.info("Belum ada data.")
    else:
        x=df.assign(month=df.date.dt.month,year=df.date.dt.year).groupby(["year","month"],as_index=False).revenue.sum()
        pivot=x.pivot(index="year",columns="month",values="revenue").fillna(0)
        st.plotly_chart(px.imshow(pivot,labels=dict(x="Month",y="Year",color="Revenue"),title="Sales Seasonality Heatmap"),use_container_width=True)
        st.caption("Pola musiman perlu beberapa tahun histori untuk kesimpulan yang lebih andal.")

elif page=="Target Planning":
    target=st.number_input("Annual revenue target (IDR)",min_value=0.0,value=10000000000.0,step=100000000.0)
    growth=st.slider("Target growth (%)",0,100,10)
    planned=target*(1+growth/100)
    st.metric("Planned Annual Target",f"Rp{planned:,.0f}")
    if not df.empty:
        actual=df.revenue.sum()
        st.metric("Actual Revenue (all imported data)",f"Rp{actual:,.0f}","Achievement "+f"{actual/planned*100:.1f}%" if planned else None)
    st.info("Untuk alokasi bulanan berbasis seasonality, impor histori bulanan yang lengkap terlebih dahulu.")

elif page=="What-If Simulator":
    base=float(df.revenue.sum()) if not df.empty else 0
    growth=st.slider("Simulated revenue growth (%)",-50,100,10)
    newcust=st.number_input("Tambahan customer",0,1000,0)
    avgcust=st.number_input("Estimasi revenue per customer (IDR)",0.0, value=0.0,step=1000000.0)
    projected=base*(1+growth/100)+newcust*avgcust
    st.metric("Simulated Revenue",f"Rp{projected:,.0f}",f"{projected-base:,.0f} vs baseline")

elif page=="AI Sales Insights":
    if df.empty: st.info("Import data untuk menghasilkan insight.")
    else:
        total=df.revenue.sum()
        cust=df.groupby("customer").revenue.sum().sort_values(ascending=False)
        prod=df.groupby("product").revenue.sum().sort_values(ascending=False)
        st.subheader("Rule-based data insights")
        st.write(f"Total revenue pada seluruh data: **Rp{total:,.0f}**.")
        if len(cust): st.write(f"Customer terbesar: **{cust.index[0]}**, kontribusi Rp{cust.iloc[0]:,.0f} ({cust.iloc[0]/total*100:.1f}%).")
        if len(prod): st.write(f"Produk terbesar: **{prod.index[0]}**, revenue Rp{prod.iloc[0]:,.0f}.")
        st.caption("Ini adalah insight berbasis aturan dan data lokal, bukan generative AI. Integrasi AI API memerlukan kredensial dan konfigurasi tambahan.")

elif page=="Reports":
    if df.empty: st.info("Belum ada data untuk dilaporkan.")
    else:
        st.metric("Total Revenue",f"Rp{df.revenue.sum():,.0f}")
        st.dataframe(df.groupby(["channel","category"],as_index=False).revenue.sum(),use_container_width=True)
        st.download_button("Download report Excel",df.to_csv(index=False).encode(),"sales_report.csv","text/csv")

elif page=="Team & Audit":
    st.subheader("User management")
    st.write("Akun awal: admin / ChangeMe123! dan manager / ChangeMe123!. Ganti password sebelum deployment.")
    with st.form("newuser"):
        username=st.text_input("Username baru")
        password=st.text_input("Password baru",type="password")
        role=st.selectbox("Role",["Sales User","Sales Manager","Viewer","Administrator"])
        add=st.form_submit_button("Tambah user")
    if add:
        if st.session_state.role!="Administrator": st.error("Hanya Administrator.")
        elif username and password:
            try:
                with conn() as c: c.execute("INSERT INTO users VALUES (?,?,?)",(username,hashlib.sha256(password.encode()).hexdigest(),role))
                log("Create user "+username); st.success("User dibuat.")
            except Exception as e: st.error(str(e))
    with conn() as c: audit=pd.read_sql_query("SELECT * FROM audit ORDER BY id DESC LIMIT 200",c)
    st.subheader("Audit log"); st.dataframe(audit,use_container_width=True)

st.sidebar.divider()
st.sidebar.caption(f"{len(df):,} transaksi tersimpan")
