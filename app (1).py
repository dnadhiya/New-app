"""
Aplikasi Daftar Tugas Harian (To-Do List)
Berbasis Streamlit + Session State

Cara menjalankan:
    pip install streamlit
    streamlit run app.py
"""

from datetime import date, datetime, time, timedelta

import streamlit as st

# ---------------------------------------------------------------------------
# Konfigurasi halaman
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Daftar Tugas Harian", page_icon="✅", layout="centered")

PRIORITAS = ["Tinggi", "Sedang", "Rendah"]
IKON_PRIORITAS = {"Tinggi": "🔴", "Sedang": "🟡", "Rendah": "🟢"}
FORMAT_TENGGAT = "%d %b %Y, %I:%M %p"  # contoh: 05 Dec 2026, 09:30 AM


# ---------------------------------------------------------------------------
# Inisialisasi Session State
# ---------------------------------------------------------------------------
def init_state():
    """Siapkan variabel di session_state hanya sekali (saat pertama dibuka)."""
    if "tugas" not in st.session_state:
        st.session_state.tugas = []  # daftar dictionary tugas
    if "next_id" not in st.session_state:
        st.session_state.next_id = 1  # penghitung ID unik
    if "notif_terkirim" not in st.session_state:
        st.session_state.notif_terkirim = set()  # {(id_tugas, jenis)} agar tidak berulang
    if "antrean_toast" not in st.session_state:
        st.session_state.antrean_toast = []  # [(teks, ikon)] menunggu ditampilkan


# ---------------------------------------------------------------------------
# Fungsi-fungsi pengelola tugas (CRUD)
# ---------------------------------------------------------------------------
def tambah_tugas():
    """Callback tombol Tambah: membaca input dari session_state lalu menyimpannya."""
    judul = st.session_state.input_judul.strip()
    if not judul:
        st.session_state.pesan = ("warning", "Judul tugas tidak boleh kosong.")
        return

    # Ubah input jam 12-jam (1-12 + AM/PM) menjadi objek datetime
    jam = st.session_state.input_jam % 12
    if st.session_state.input_ampm == "PM":
        jam += 12
    tenggat = datetime.combine(
        st.session_state.input_tanggal, time(jam, st.session_state.input_menit)
    )

    st.session_state.tugas.append(
        {
            "id": st.session_state.next_id,
            "judul": judul,
            "prioritas": st.session_state.input_prioritas,
            "tenggat": tenggat,
            "selesai": False,
            "dibuat": datetime.now().strftime("%d %b %Y %H:%M"),
        }
    )
    st.session_state.next_id += 1
    st.session_state.input_judul = ""  # kosongkan kolom input
    st.session_state.pesan = ("success", f"Tugas '{judul}' berhasil ditambahkan.")


def terlambat(t):
    """Tugas dianggap terlambat jika belum selesai dan tenggat sudah lewat."""
    return (not t["selesai"]) and t["tenggat"] < datetime.now()


def ubah_status(id_tugas):
    """Balikkan status selesai/belum dari sebuah tugas."""
    for t in st.session_state.tugas:
        if t["id"] == id_tugas:
            t["selesai"] = not t["selesai"]
            if t["selesai"]:
                st.session_state.pesan = ("success", f"Tugas '{t['judul']}' ditandai selesai. 🎉")
            break


def hapus_tugas(id_tugas):
    """Hapus satu tugas berdasarkan ID."""
    st.session_state.tugas = [t for t in st.session_state.tugas if t["id"] != id_tugas]
    st.session_state.pesan = ("info", "Tugas dihapus.")


def hapus_yang_selesai():
    """Hapus semua tugas yang sudah selesai."""
    jumlah = sum(t["selesai"] for t in st.session_state.tugas)
    st.session_state.tugas = [t for t in st.session_state.tugas if not t["selesai"]]
    st.session_state.pesan = ("info", f"{jumlah} tugas selesai dihapus.")


def hapus_semua():
    """Kosongkan seluruh daftar tugas."""
    st.session_state.tugas = []
    st.session_state.pesan = ("info", "Semua tugas telah dihapus.")


# ---------------------------------------------------------------------------
# Tampilan
# ---------------------------------------------------------------------------
def tampilkan_pesan():
    """Tampilkan notifikasi (toast) aksi pengguna dan antrean pengingat tenggat."""
    pesan = st.session_state.pop("pesan", None)
    if pesan:
        jenis, teks = pesan
        if jenis == "warning":
            st.warning(teks)  # kesalahan input tetap tampil di halaman
        else:
            st.toast(teks, icon="✅" if jenis == "success" else "ℹ️")

    # Pengingat tenggat yang dikirim oleh pemantau_tenggat()
    for teks, ikon in st.session_state.antrean_toast:
        st.toast(teks, icon=ikon)
    st.session_state.antrean_toast = []


def tampilkan_sidebar():
    """Pengaturan notifikasi."""
    with st.sidebar:
        st.header("🔔 Notifikasi")
        st.toggle("Aktifkan pengingat tenggat", value=True, key="notif_aktif")
        st.slider(
            "Ingatkan sebelum tenggat (menit)",
            min_value=5,
            max_value=120,
            value=15,
            step=5,
            key="notif_menit",
            disabled=not st.session_state.notif_aktif,
        )
        st.caption("Aplikasi memeriksa tenggat setiap 30 detik selama halaman terbuka.")


def cek_notifikasi():
    """Cari tugas yang hampir jatuh tempo / sudah terlambat. Return True jika ada notifikasi baru."""
    if not st.session_state.get("notif_aktif", True):
        return False

    batas = timedelta(minutes=st.session_state.get("notif_menit", 15))
    sekarang = datetime.now()
    ada_baru = False

    for t in st.session_state.tugas:
        if t["selesai"]:
            continue
        sisa = t["tenggat"] - sekarang

        if sisa <= timedelta(0):
            kunci, teks, ikon = (
                (t["id"], "terlambat"),
                f"'{t['judul']}' sudah melewati tenggat "
                f"({t['tenggat'].strftime(FORMAT_TENGGAT)}).",
                "⚠️",
            )
        elif sisa <= batas:
            menit = max(1, round(sisa.total_seconds() / 60))
            kunci, teks, ikon = (
                (t["id"], "segera"),
                f"'{t['judul']}' jatuh tempo {menit} menit lagi "
                f"({t['tenggat'].strftime('%I:%M %p')}).",
                "⏳",
            )
        else:
            continue

        if kunci not in st.session_state.notif_terkirim:
            st.session_state.notif_terkirim.add(kunci)
            st.session_state.antrean_toast.append((teks, ikon))
            ada_baru = True

    return ada_baru


@st.fragment(run_every="30s")
def pemantau_tenggat():
    """Berjalan otomatis tiap 30 detik; bila ada pengingat baru, muat ulang halaman."""
    if cek_notifikasi():
        st.rerun(scope="app")


def tampilkan_form():
    st.subheader("➕ Tambah Tugas Baru")
    kol1, kol2 = st.columns([3, 1])
    kol1.text_input(
        "Judul tugas",
        key="input_judul",
        placeholder="Contoh: Mengerjakan laporan",
        label_visibility="collapsed",
    )
    kol2.selectbox(
        "Prioritas",
        PRIORITAS,
        index=1,
        key="input_prioritas",
        label_visibility="collapsed",
    )

    st.markdown("**⏰ Tenggat waktu**")
    t1, t2, t3, t4 = st.columns([2.2, 1, 1, 1])
    t1.date_input(
        "Tanggal tenggat",
        value=date.today(),
        min_value=date.today(),
        format="DD/MM/YYYY",
        key="input_tanggal",
    )
    t2.selectbox("Jam", list(range(1, 13)), index=8, key="input_jam")  # default 9
    t3.selectbox(
        "Menit", list(range(60)), index=0, format_func=lambda m: f"{m:02d}", key="input_menit"
    )
    t4.selectbox("AM/PM", ["AM", "PM"], index=0, key="input_ampm")

    st.button("Tambah Tugas", on_click=tambah_tugas, use_container_width=True, type="primary")


def tampilkan_statistik():
    total = len(st.session_state.tugas)
    selesai = sum(t["selesai"] for t in st.session_state.tugas)
    belum = total - selesai
    lewat = sum(terlambat(t) for t in st.session_state.tugas)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total", total)
    k2.metric("Belum Selesai", belum)
    k3.metric("Selesai", selesai)
    k4.metric("Terlambat", lewat)

    if total:
        st.progress(selesai / total, text=f"Progres: {selesai}/{total} tugas selesai")


def tampilkan_daftar():
    st.subheader("📋 Daftar Tugas")

    # Filter & urutan
    f1, f2 = st.columns(2)
    filter_status = f1.radio(
        "Tampilkan", ["Semua", "Belum selesai", "Selesai"], horizontal=True
    )
    filter_prioritas = f2.multiselect("Prioritas", PRIORITAS, default=PRIORITAS)

    tugas = st.session_state.tugas
    if filter_status == "Belum selesai":
        tugas = [t for t in tugas if not t["selesai"]]
    elif filter_status == "Selesai":
        tugas = [t for t in tugas if t["selesai"]]
    tugas = [t for t in tugas if t["prioritas"] in filter_prioritas]

    # Urutkan: belum selesai dulu, lalu tenggat terdekat, lalu prioritas tinggi -> rendah
    tugas = sorted(
        tugas,
        key=lambda t: (t["selesai"], t["tenggat"], PRIORITAS.index(t["prioritas"])),
    )

    if not tugas:
        st.info("Belum ada tugas yang sesuai. Tambahkan tugas baru di atas! 🎉")
        return

    for t in tugas:
        c1, c2, c3 = st.columns([0.6, 6, 1])
        c1.checkbox(
            "selesai",
            value=t["selesai"],
            key=f"cek_{t['id']}",
            on_change=ubah_status,
            args=(t["id"],),
            label_visibility="collapsed",
        )
        judul = f"~~{t['judul']}~~" if t["selesai"] else f"**{t['judul']}**"
        info_tenggat = f"⏰ {t['tenggat'].strftime(FORMAT_TENGGAT)}"
        if terlambat(t):
            info_tenggat += " — ⚠️ **Terlambat**"
        c2.markdown(
            f"{IKON_PRIORITAS[t['prioritas']]} {judul}  \n"
            f"<small>Prioritas {t['prioritas']} • {info_tenggat} • dibuat {t['dibuat']}</small>",
            unsafe_allow_html=True,
        )
        c3.button("🗑️", key=f"hapus_{t['id']}", on_click=hapus_tugas, args=(t["id"],))


def tampilkan_aksi_massal():
    if not st.session_state.tugas:
        return
    st.divider()
    a1, a2 = st.columns(2)
    a1.button("Hapus yang selesai", on_click=hapus_yang_selesai, use_container_width=True)
    a2.button("Hapus semua", on_click=hapus_semua, use_container_width=True)


# ---------------------------------------------------------------------------
# Program utama
# ---------------------------------------------------------------------------
def main():
    init_state()

    st.title("✅ Daftar Tugas Harian")
    st.caption(f"Hari ini: {datetime.now().strftime('%A, %d %B %Y')}")

    tampilkan_sidebar()
    tampilkan_pesan()
    tampilkan_form()
    st.divider()
    tampilkan_statistik()
    st.divider()
    tampilkan_daftar()
    tampilkan_aksi_massal()
    pemantau_tenggat()


if __name__ == "__main__":
    main()
