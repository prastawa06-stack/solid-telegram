import streamlit as st
import pandas as pd
import urllib.parse
import plotly.express as px

# ==========================================
# 1. KONFIGURASI HALAMAN STREAMLIT
# ==========================================
st.set_page_config(
    page_title="Dashboard Kesimpulan Kerja Livechat",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# 2. SPREADSHEET ID GOOGLE SHEETS
# ==========================================
# File 1: Kinerja Livechat
SPREADSHEET_ID_KINERJA = "1BhhkorL74gOyyDuBkWfdyZmaTqcBPH34VNNj6HmH208"

# File 2: KPI Livechat (Baru)
SPREADSHEET_ID_KPI = "1oX05jZTGEUexmcSw82kNrawnJ0-X-H7XmqtWA3xMH24"

# ==========================================
# 3. FUNGSI LOAD DATA TAB KINERJA CHAT HARIAN
# ==========================================
@st.cache_data(ttl=10)
def load_sheet_data(sheet_id, sheet_name):
    encoded_sheet_name = urllib.parse.quote(sheet_name)
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={encoded_sheet_name}"
    try:
        df = pd.read_csv(url)
        df = df.dropna(how='all', axis=1).dropna(how='all', axis=0)
        if df.empty:
            return None
        
        new_columns = []
        for col in df.columns:
            if "Unnamed" in str(col):
                new_columns.append("TOTAL")
            else:
                new_columns.append(str(col))
        df.columns = new_columns
        return df
    except Exception:
        return None

# ==========================================
# 4. FUNGSI LOAD & PARSING KPI LIVECHAT BARU
# ==========================================
@st.cache_data(ttl=10)
def load_kpi_livechat_parsed(sheet_id):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv"

    try:
        # Membaca seluruh data CSV
        df_raw = pd.read_csv(url, dtype=str)

        if df_raw.empty:
            return (
                pd.DataFrame(),
                pd.DataFrame(),
                pd.DataFrame(),
                "File Spreadsheet KPI Livechat masih kosong.",
            )

        # 1. Bersihkan nama kolom & Ganti 'Unnamed' menjadi 'TOTAL'
        new_columns = []
        for col in df_raw.columns:
            col_str = str(col).strip()
            if "unnamed" in col_str.lower():
                new_columns.append("TOTAL")
            else:
                new_columns.append(col_str)

        df_raw.columns = new_columns

        # 2. Cari Kolom Nama Karyawan (kolom pertama)
        col_nama = df_raw.columns[0]

        # Filter baris yang valid (menggunakan regex \b agar MARCELINO tidak terfilter)
        df_clean = df_raw[
            df_raw[col_nama].notna()
            & (df_raw[col_nama].astype(str).str.strip() != "")
            & (
                ~df_raw[col_nama]
                .astype(str)
                .str.upper()
                .str.contains(r"\b(NAMA|NO|TOTAL|JUMLAH)\b", regex=True, na=False)
            )
        ].copy()

        if df_clean.empty:
            return (
                pd.DataFrame(),
                pd.DataFrame(),
                pd.DataFrame(),
                "Tidak ada data karyawan yang valid ditemukan.",
            )

        # Rename kolom pertama agar seragam
        df_clean = df_clean.rename(columns={col_nama: "NAMA KARYAWAN"})

        # A. PARSING TABEL DETAIL HARIAN
        df_harian = df_clean.fillna("").copy()

        # B. HITUNG AUTOMATIS PERFORMANCE KARYAWAN
        base_point = 100
        list_perf = []

        for idx, row in df_clean.iterrows():
            nama = str(row["NAMA KARYAWAN"]).strip()
            total_deduction = 0

            # Hitung total minus dari tanggal/kolom potongan
            for col in df_clean.columns:
                if col not in ["NAMA KARYAWAN", "TOTAL"]:
                    val_str = str(row[col]).strip()
                    try:
                        val_num = float(val_str)
                        if val_num < 0:
                            total_deduction += abs(val_num)
                    except ValueError:
                        pass

            real_point = max(0, base_point - total_deduction)
            perf_pct = (real_point / base_point) * 100

            list_perf.append(
                {
                    "NAMA KARYAWAN": nama,
                    "REAL POINT PER PERIODE": f"{int(real_point)} Point",
                    "PERFORMANCE": f"{perf_pct:.2f}%",
                }
            )

        df_perf = pd.DataFrame(list_perf)

        # C. TABEL RULES / ATURAN
        df_rules = pd.DataFrame(
            {
                "PELANGGARAN / RULES": [
                    "TELAT",
                    "TIDUR",
                    "MAIN GAME",
                    "NONTON (SHIFT PAGI)",
                    "IJIN TIDAK JELAS / ALPHA",
                    "KELUAR LEBIH DARI 10 MENIT",
                    "LALAI / TIDAK FOKUS MEMBALAS LC",
                    "BANED CHAT",
                    "CLOSE CHAT = BANNED",
                ],
                "POTONGAN POIN": [
                    "-3 Point",
                    "-3 Point",
                    "-5 Point",
                    "-3 Point",
                    "-30 Point",
                    "-10 Point",
                    "-1 Point",
                    "-3 Point",
                    "-3 Point",
                ],
            }
        )

        return df_perf, df_harian, df_rules, None

    except Exception as e:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), str(e)

# ==========================================
# 5. FUNGSI RENDER TAMPILAN TAB CHAT
# ==========================================
def render_tab_content(df, tab_title, is_cost=False):
    st.markdown(f"### {tab_title}")
    
    if df is not None and not df.empty:
        col_table, col_metric = st.columns([3, 1])
        
        with col_table:
            st.dataframe(df, use_container_width=True, hide_index=True)
            
        with col_metric:
            if "TOTAL" in df.columns:
                if is_cost:
                    clean_series = pd.to_numeric(
                        df["TOTAL"].astype(str)
                        .str.replace('$', '', regex=False)
                        .str.replace('.', '', regex=False)
                        .str.replace(',', '.', regex=False)
                        .str.strip(), 
                        errors='coerce'
                    ).fillna(0)
                    total_val = clean_series.iloc[:-1].sum() if len(clean_series) > 1 else clean_series.sum()
                    st.metric("Total Biaya", f"${total_val:,.2f}", "Juli 2026")
                else:
                    clean_series = pd.to_numeric(
                        df["TOTAL"].astype(str)
                        .str.replace('.', '', regex=False)
                        .str.replace(',', '.', regex=False)
                        .str.strip(), 
                        errors='coerce'
                    ).fillna(0)
                    
                    last_val = clean_series.iloc[-1] if len(clean_series) > 0 else 0
                    sum_except_last = clean_series.iloc[:-1].sum()
                    total_chat = int(last_val) if abs(sum_except_last - last_val) < 2 and last_val > 0 else int(clean_series.sum())
                    
                    st.metric("Total Interaksi", f"{total_chat:,}".replace(",", "."), "Juli 2026")
                    st.metric("Rata-rata / Hari", f"{int(total_chat/31):,} Sesi".replace(",", "."), "31 Hari")

        st.markdown("---")
        
        date_cols = [c for c in df.columns if str(c).isdigit()]
        if date_cols:
            daily_totals = []
            list_tanggal = []
            
            for col in date_cols:
                val = pd.to_numeric(df[col].astype(str).str.replace('.', '', regex=False), errors='coerce').sum()
                daily_totals.append(val)
                list_tanggal.append(f"{col} Jul")
            
            data_trend = {"Tanggal": list_tanggal, "Total": daily_totals}
            df_trend = pd.DataFrame(data_trend)
            
            fig_line = px.line(
                df_trend, 
                x="Tanggal", 
                y="Total", 
                title=f"📈 Tren Chat Masuk Harian ({tab_title})", 
                markers=True, 
                line_shape="spline"
            )
            fig_line.update_traces(line_color="#00D26A", line_width=3)
            st.plotly_chart(fig_line, use_container_width=True)

        toko_col = df.columns[0]
        df_toko = df[~df[toko_col].astype(str).str.upper().str.contains("TOTAL|JUMLAH", na=False)].copy()
        
        if "TOTAL" in df_toko.columns:
            if is_cost:
                df_toko["Nilai"] = pd.to_numeric(
                    df_toko["TOTAL"].astype(str)
                    .str.replace('$', '', regex=False)
                    .str.replace('.', '', regex=False)
                    .str.replace(',', '.', regex=False), 
                    errors='coerce'
                ).fillna(0)
            else:
                df_toko["Nilai"] = pd.to_numeric(
                    df_toko["TOTAL"].astype(str)
                    .str.replace('.', '', regex=False)
                    .str.replace(',', '.', regex=False), 
                    errors='coerce'
                ).fillna(0)
            
            fig_bar = px.bar(
                df_toko, 
                x=toko_col, 
                y="Nilai", 
                title=f"📊 Perbandingan Total per Toko ({tab_title})",
                color="Nilai", 
                color_continuous_scale="Viridis",
                labels={toko_col: "Toko", "Nilai": "Total"}
            )
            st.plotly_chart(fig_bar, use_container_width=True)

    else:
        st.warning(f"⚠️ Data '{tab_title}' di Google Sheets masih kosong atau nama tab tidak sesuai.")

# ==========================================
# 6. SIDEBAR NAVIGATION
# ==========================================
st.sidebar.title("💬 Audit Livechat")
st.sidebar.caption("INVENTARIS & PERFORMANCE TOKO")
st.sidebar.markdown("---")

menu_pilihan = st.sidebar.radio(
    "📌 Pilih Tampilan Dashboard:",
    ["📊 Kinerja Livechat", "🎯 KPI Livechat"]
)

st.sidebar.markdown("---")

if st.sidebar.button("🔄 Refresh Data Realtime"):
    st.cache_data.clear()
    st.rerun()

# ==========================================
# 7. HEADER DASHBOARD
# ==========================================
st.title("Dashboard Kesimpulan Kerja Livechat (Live Online)")
st.caption("Data terhubung langsung secara real-time dari Google Sheets.")
st.markdown("---")

# ==========================================
# 8. HALAMAN 1: KINERJA LIVECHAT
# ==========================================
if menu_pilihan == "📊 Kinerja Livechat":
    st.subheader("📊 Kategori Kinerja Livechat")

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "💬 TOTAL CHAT JULI 2026", 
        "🪙 PEMAKAIAN TOKEN LC BARU", 
        "🤖 PENANGANAN AI ONLY", 
        "👨‍💻 PENANGANAN ADMIN", 
        "⏳ PENANGANAN ANTRIAN",
        "⚡ PENANGANAN ANTRIAN + AI"
    ])

    with tab1:
        render_tab_content(load_sheet_data(SPREADSHEET_ID_KINERJA, "TOTAL CHAT"), "TOTAL CHAT JULI 2026")

    with tab2:
        render_tab_content(load_sheet_data(SPREADSHEET_ID_KINERJA, "PEMAKAIAN TOKEN LC BARU"), "PEMAKAIAN TOKEN LC BARU", is_cost=True)

    with tab3:
        render_tab_content(load_sheet_data(SPREADSHEET_ID_KINERJA, "PENANGANAN AI ONLY"), "PENANGANAN AI ONLY")

    with tab4:
        render_tab_content(load_sheet_data(SPREADSHEET_ID_KINERJA, "PENANGANAN ADMIN"), "PENANGANAN ADMIN")

    with tab5:
        render_tab_content(load_sheet_data(SPREADSHEET_ID_KINERJA, "PENANGANAN ANTRIAN"), "PENANGANAN ANTRIAN")

    with tab6:
        render_tab_content(load_sheet_data(SPREADSHEET_ID_KINERJA, "PENANGANAN ANTRIAN + AI"), "PENANGANAN ANTRIAN + AI")

# ==========================================
# 9. HALAMAN 2: KPI LIVECHAT
# ==========================================
elif menu_pilihan == "🎯 KPI Livechat":
    st.subheader("🎯 Key Performance Indicators (KPI) Livechat Karyawan")
    st.caption("Data terhubung otomatis dari file Spreadsheet 'KPI Livechat' Baru.")

    df_perf, df_harian, df_rules, err_msg = load_kpi_livechat_parsed(SPREADSHEET_ID_KPI)

    if err_msg:
        st.error(f"⚠️ Detail Eror Pembacaan Google Sheets KPI Baru: {err_msg}")
    elif not df_perf.empty:
        tab_summary, tab_detail, tab_rules = st.tabs([
            "🏆 Performance Karyawan", 
            "📅 Detail Potongan Poin Harian", 
            "📜 Aturan & Rules Poin"
        ])

        with tab_summary:
            st.markdown("### 🏆 Rangkuman Performance Karyawan")
            col_tabel, col_grafik = st.columns([2, 2])
            
            with col_tabel:
                st.dataframe(df_perf, use_container_width=True, hide_index=True)
                
            with col_grafik:
                df_perf_clean = df_perf.copy()
                df_perf_clean["Nilai_%"] = pd.to_numeric(
                    df_perf_clean["PERFORMANCE"].astype(str).str.replace('%', '', regex=False), 
                    errors='coerce'
                ).fillna(0)
                
                fig_perf = px.bar(
                    df_perf_clean, 
                    x="NAMA KARYAWAN", 
                    y="Nilai_%",
                    title="📊 Grafik Performance Karyawan (%)",
                    color="Nilai_%", 
                    color_continuous_scale="RdYlGn",
                    range_y=[50, 105], 
                    labels={"Nilai_%": "Performance (%)", "NAMA KARYAWAN": "Nama"}
                )
                st.plotly_chart(fig_perf, use_container_width=True)

        with tab_detail:
            st.markdown("### 📅 Detail Absensi / Potongan Poin Harian Tanggal 1–31")
            st.dataframe(df_harian, use_container_width=True, hide_index=True)

        with tab_rules:
            st.markdown("### 📜 Ketentuan Pelanggaran & Potongan Poin")
            st.dataframe(df_rules, use_container_width=True, hide_index=True)

        st.markdown("---")

        col_m1, col_m2, col_m3 = st.columns(3)
        with col_m1:
            st.metric("🎯 Target Warning Limit", "95.00%", "Urgent Limit: 90.00%")
        with col_m2:
            st.metric("👥 Total Karyawan Terdata", f"{len(df_perf)} Karyawan")
        with col_m3:
            st.metric("⭐ Status Data", "Live Sync File KPI Baru", "Aktif")

    else:
        st.error("⚠️ Data tidak dapat ditemukan atau file spreadsheet 'KPI Livechat' baru masih kosong.")