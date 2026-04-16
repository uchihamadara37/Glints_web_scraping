from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import time
import csv
import json
import pandas as pd
import os

# ── STEP 1: Konfigurasi ──────────────────────────────────────────
keyword = "editor"
keyword_url = keyword.replace(" ", "+")
page = 1
url = f"https://glints.com/id/opportunities/jobs/explore?keyword={keyword_url}&country=ID&locationName=All+Cities%2FProvinces&page={page}"

# KEYWORD     = "data analyst"
MAX_PAGES   = 10          # jumlah halaman yang ingin di-scrape
SESSION     = "glints_session.json"
OUTPUT_CSV  = "glints_jobs_editor.csv"

all_jobs = []


def scroll_natural(page, step=300, delay=0.3, max_scrolls=100):
    """
    Scroll sedikit demi sedikit seperti manusia.
    step   = pixel per scroll (default 300px)
    delay  = jeda antar scroll dalam detik
    """
    print("Mulai scroll natural...")
    prev_height = 0
    popup_dismissed = False

    for i in range(max_scrolls):
        # Scroll ke bawah sebesar 'step' pixel
        page.mouse.wheel(0, step)
        time.sleep(delay)
        
        # Scroll pertama kali → popup kemungkinan muncul → klik pojok kiri atas
        if i == 0 and not popup_dismissed:
            time.sleep(1)  # tunggu popup muncul dulu
            page.mouse.click(1, 1)  # klik 1px pojok kiri atas
            print("  Klik pojok kiri atas untuk tutup popup")
            popup_dismissed = True
            time.sleep(0.5)

        # Cek posisi scroll sekarang
        current_pos = page.evaluate("window.scrollY + window.innerHeight")
        total_height = page.evaluate("document.body.scrollHeight")

        print(f"  Scroll {i+1}: posisi {current_pos}px / total {total_height}px")

        # Jika sudah sampai bawah dan tinggi tidak berubah → berhenti
        if current_pos >= total_height and total_height == prev_height:
            print("  Sudah sampai bawah halaman.")
            break

        prev_height = total_height

with open("glints_session.json", "r") as f:
    raw = json.load(f)
    
cookies = [
    {
        "name": k,
        "value": v,
        "domain": ".glints.com",
        "path": "/",
        "sameSite": "Lax"
    }
    for k, v in raw.items()
]

def parse_jobs_from_next_data(html):
    soup = BeautifulSoup(html, "html.parser")
    
    # Ambil tag <script id="__NEXT_DATA__">
    script_tag = soup.find("script", id="__NEXT_DATA__")
    if not script_tag:
        print("❌ __NEXT_DATA__ tidak ditemukan!")
        return []
    
    # Parse JSON
    data = json.loads(script_tag.string)
    
    # Navigasi ke list job
    jobs_raw = data["props"]["pageProps"]["initialJobs"]["jobsInPage"]
    
    job_data = []
    for job in jobs_raw:
        try:
            # Judul
            title = job.get("title", "N/A")
            
            # Tipe pekerjaan (FULLTIME, INTERNSHIP, dll)
            job_type = job.get("type", "N/A")

            # Perusahaan
            company = job.get("company", {}).get("name", "N/A")
            
            # Lokasi — ambil formattedName dari hierarki
            loc = job.get("location", {})
            location_name = loc.get("formattedName", "")
            parents = loc.get("parents", []) or []
            # Gabungkan city & province
            parent_names = [p.get("formattedName", "") for p in parents if p.get("formattedName")]
            full_location = ", ".join(filter(None, [location_name] + parent_names[:2]))
            
            # Gaji
            salaries = job.get("salaries", []) or []
            if salaries:
                s = salaries[0]
                gaji = f"Rp {s.get('minAmount',0):,} - {s.get('maxAmount',0):,} / {s.get('salaryMode','')}"
            else:
                gaji = "Tidak Ditampilkan"
            
            # Skills
            skills = [sk.get("skill", {}).get("name", "") for sk in job.get("skills", []) or []]
            skills_str = ", ".join(filter(None, skills))

            # Tanggal update
            updated_at = job.get("updatedAt", "N/A")
            
            # Work arrangement (ONSITE, REMOTE, dll)
            work_arr = job.get("workArrangementOption", "N/A")
            
            # Link
            job_id = job.get("id", "")
            link = f"https://glints.com/id/opportunities/jobs/{title.lower().replace(' ', '-')}/{job_id}"

            job_data.append({
                "Judul": title,
                "Perusahaan": company,
                "Lokasi": full_location,
                "Tipe": job_type,
                "Work Arrangement": work_arr,
                "Gaji": gaji,
                "Skills": skills_str,
                "Update": updated_at,
                "Link": link
            })

        except Exception as e:
            print(f"  Skip 1 job: {e}")
            continue

    print(f"✅ Berhasil parse {len(job_data)} lowongan dari __NEXT_DATA__")
    return job_data

# ── STEP 2: Buka browser dan halaman ────────────────────────────
with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)  # False = browser terlihat
    context = browser.new_context(storage_state=SESSION)
    # context.add_cookies(cookies)
    
    # page = browser.new_page()
    page = context.new_page()

    for page_num in range(1, MAX_PAGES + 1):
        url = (
            f"https://glints.com/id/opportunities/jobs/explore"
            f"?keyword={keyword_url}&country=ID"
            f"&locationName=All+Cities%2FProvinces&page={page_num}"
        )

        print(f"\n{'='*50}")
        print(f"📄 Halaman {page_num}: {url}")
        page.goto(url, wait_until="domcontentloaded")
        time.sleep(8)  # tunggu render awal

        scroll_natural(page, step=800, delay=2, max_scrolls=10)
        time.sleep(3)  # tunggu load setelah scroll

        html  = page.content()
        jobs  = parse_jobs_from_next_data(html)
        print(f"  ✅ {len(jobs)} lowongan ditemukan di halaman {page_num}")

        all_jobs.extend(jobs)

        # Jeda antar halaman agar tidak dikira bot
        if page_num < MAX_PAGES:
            print(f"  ⏳ Jeda 3 detik sebelum halaman berikutnya...")
            time.sleep(3)

    # print(f"Membuka: {url}")
    # page.goto(url, wait_until="domcontentloaded")
    # time.sleep(8)  # tunggu render awal

    # ── STEP 3: Scroll bertahap sampai semua konten termuat ──────
    # print("Mulai scroll...")
    # prev_height = -1
    # scroll_count = 0
    # max_scrolls = 20  # maksimal 20x scroll
    
    # scroll_natural(page, step=300, delay=4, max_scrolls=40)
    # time.sleep(5)  # tunggu konten baru load setelah scroll terakhir

    # ── STEP 4: Ambil HTML setelah semua konten termuat ──────────
    html = page.content()
    # browser.close()
    
# save html ke file untuk debugging
with open("page_1.html", "w", encoding="utf-8") as f:
    f.write(html)
    
print("Scroll selesai, mulai proses parsing...")

print("\nMulai parsing...")
# ── STEP 6: Ekstrak data dari setiap job card ────────────────────
def parse_jobs_from_next_data(html):
    soup = BeautifulSoup(html, "html.parser")
    
    # Ambil tag <script id="__NEXT_DATA__">
    script_tag = soup.find("script", id="__NEXT_DATA__")
    if not script_tag:
        print("❌ __NEXT_DATA__ tidak ditemukan!")
        return []
    
    # Parse JSON
    data = json.loads(script_tag.string)
    
    # Navigasi ke list job
    jobs_raw = data["props"]["pageProps"]["initialJobs"]["jobsInPage"]
    
    job_data = []
    for job in jobs_raw:
        try:
            # Judul
            title = job.get("title", "N/A")
            
            # Tipe pekerjaan (FULLTIME, INTERNSHIP, dll)
            job_type = job.get("type", "N/A")

            # Perusahaan
            company = job.get("company", {}).get("name", "N/A")
            
            # Lokasi — ambil formattedName dari hierarki
            loc = job.get("location", {})
            location_name = loc.get("formattedName", "")
            parents = loc.get("parents", []) or []
            # Gabungkan city & province
            parent_names = [p.get("formattedName", "") for p in parents if p.get("formattedName")]
            full_location = ", ".join(filter(None, [location_name] + parent_names[:2]))
            
            # Gaji
            salaries = job.get("salaries", []) or []
            if salaries:
                s = salaries[0]
                gaji = f"Rp {s.get('minAmount',0):,} - {s.get('maxAmount',0):,} / {s.get('salaryMode','')}"
            else:
                gaji = "Tidak Ditampilkan"
            
            # Skills
            skills = [sk.get("skill", {}).get("name", "") for sk in job.get("skills", []) or []]
            skills_str = ", ".join(filter(None, skills))

            # Tanggal update
            updated_at = job.get("updatedAt", "N/A")
            
            # Work arrangement (ONSITE, REMOTE, dll)
            work_arr = job.get("workArrangementOption", "N/A")
            
            # Link
            job_id = job.get("id", "")
            link = f"https://glints.com/id/opportunities/jobs/{title.lower().replace(' ', '-')}/{job_id}"

            job_data.append({
                "Judul": title,
                "Perusahaan": company,
                "Lokasi": full_location,
                "Tipe": job_type,
                "Work Arrangement": work_arr,
                "Gaji": gaji,
                "Skills": skills_str,
                "Update": updated_at,
                "Link": link
            })

        except Exception as e:
            print(f"  Skip 1 job: {e}")
            continue

    print(f"✅ Berhasil parse {len(job_data)} lowongan dari __NEXT_DATA__")
    return job_data

jobs = parse_jobs_from_next_data(html)
# ── STEP 7: Tampilkan & simpan ke CSV ────────────────────────────
for job in jobs:
    print(job)
    
df_new = pd.DataFrame(all_jobs)

if os.path.exists(OUTPUT_CSV):
    df_existing = pd.read_csv(OUTPUT_CSV)
    df_final    = pd.concat([df_existing, df_new], ignore_index=True)
    df_final    = df_final.drop_duplicates(subset=["Link"])  # hindari duplikat
    print(f"\n📊 Data lama: {len(df_existing)} baris → Setelah concat: {len(df_final)} baris")
else:
    df_final = df_new
    print(f"\n📊 File baru dibuat dengan {len(df_final)} baris")

df_final.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
print(f"💾 Tersimpan: {OUTPUT_CSV}")