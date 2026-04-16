import time
from playwright.sync_api import sync_playwright

import json
import re
from bs4 import BeautifulSoup
import pandas as pd
import os


SESSION    = "glints_session.json"
# SAMPLE_URL = "https://glints.com/id/opportunities/jobs/data-analyst-internship/fab5b5ac-c439-4fad-a7e5-e05596c942c5"
OUTPUT_HTML = "detail_page2.html"

OUTPUT_CSV  = "glints_jobs_detail.csv"
OUTPUT_JSONL = "glints_jobs_raw.jsonl"

# with sync_playwright() as p:
#     browser = p.chromium.launch(headless=False)
#     context = browser.new_context(storage_state=SESSION)
#     page    = context.new_page()

#     print(f"Membuka: {SAMPLE_URL}")
#     page.goto(SAMPLE_URL, wait_until="domcontentloaded")
#     time.sleep(6)  # tunggu render

#     # Scroll sedikit agar semua konten lazy-load termuat
#     page.mouse.wheel(0, 800)
#     time.sleep(3)
#     page.mouse.wheel(0, 800)
#     time.sleep(3)

#     # Simpan HTML
#     html = page.content()
#     with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
#         f.write(html)

#     print(f"✅ HTML tersimpan di: {OUTPUT_HTML}")
#     print(f"   Ukuran: {len(html):,} karakter")

#     print("\nBrowser masih terbuka. Tekan Enter untuk menutup...")
#     input()
#     browser.close()
    
def parse_schema_json(html):
    """Ambil JSON dari <script type='application/ld+json'>"""
    soup = BeautifulSoup(html, "html.parser")
    
    script_tags = soup.find_all("script", type="application/ld+json")
    for tag in script_tags:
        try:
            data = json.loads(tag.string)
            if data.get("@type") == "JobPosting":
                return data
        except:
            continue
    return {}

def flatten_job(data, source_link=""):
    """Flatten nested JSON → dict siap masuk CSV"""
    
    # Bersihkan HTML dari description
    def strip_html(html_str):
        if not html_str:
            return ""
        return BeautifulSoup(html_str, "html.parser").get_text(separator=" ").strip()
    
    salary = data.get("baseSalary", {}).get("value", {})
    address = data.get("jobLocation", {}).get("address", {})
    geo = data.get("jobLocation", {}).get("geo", {})
    exp = data.get("experienceRequirements", {})
    edu = data.get("educationRequirements", {})

    return {
        # Info utama
        "Judul"               : data.get("title", ""),
        "Industri"            : data.get("industry", ""),
        "Tipe"                : data.get("employmentType", ""),
        "Kategori"            : data.get("occupationalCategory", ""),

        # Tanggal
        "Tanggal_Post"        : data.get("datePosted", ""),
        "Berlaku_Hingga"      : data.get("validThrough", ""),

        # Perusahaan
        "Perusahaan"          : data.get("hiringOrganization", {}).get("name", ""),
        "Website_Perusahaan"  : data.get("hiringOrganization", {}).get("sameAs", ""),
        "Logo_Perusahaan"     : data.get("hiringOrganization", {}).get("logo", ""),

        # Lokasi
        "Alamat"              : address.get("streetAddress", ""),
        "Kota"                : address.get("addressLocality", ""),
        "Provinsi"            : address.get("addressRegion", ""),
        "Negara"              : address.get("addressCountry", ""),
        "Latitude"            : geo.get("latitude", ""),
        "Longitude"           : geo.get("longitude", ""),

        # Gaji
        "Gaji_Min"            : salary.get("minValue", ""),
        "Gaji_Max"            : salary.get("maxValue", ""),
        "Gaji_Currency"       : data.get("baseSalary", {}).get("currency", ""),
        "Gaji_Unit"           : salary.get("unitText", ""),

        # Kualifikasi
        "Skills"              : data.get("skills", ""),
        "Pengalaman_Bulan"    : exp.get("monthsOfExperience", ""),
        "Pendidikan"          : edu.get("credentialCategory", ""),

        # Teks panjang (plain text, HTML sudah di-strip)
        "Deskripsi"           : strip_html(data.get("description", "")),
        "Tentang_Perusahaan"  : strip_html(data.get("employerOverview", "")),
        "Benefit"             : data.get("jobBenefits", ""),

        # Meta
        "Apply_Langsung"      : data.get("directApply", ""),
        "Link"                : source_link,
    }
    
# mulai mencoba scrape detail dari banyak link
links = pd.read_csv("glints_jobs_editor.csv")["Link"].tolist()

all_flat = []
all_raw  = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context(storage_state=SESSION)
    page    = context.new_page()

    for i, url in enumerate(links):
        print(f"[{i+1}/{len(links)}] {url}")
        try:
            page.goto(url, wait_until="domcontentloaded")
            time.sleep(3)
            page.mouse.wheel(0, 800)
            time.sleep(1)

            html     = page.content()
            raw_data = parse_schema_json(html)
            flat     = flatten_job(raw_data, source_link=url)

            all_flat.append(flat)
            all_raw.append(raw_data)

        except Exception as e:
            print(f"  ❌ Gagal: {e}")
            all_flat.append({"Link": url})  # tetap simpan baris kosong
            all_raw.append({"link": url, "error": str(e)})

        time.sleep(2)

    browser.close()

# ── Simpan CSV (flat) ──────────────────────────────
df = pd.DataFrame(all_flat)
if os.path.exists(OUTPUT_CSV):
    # Load existing, concat, drop duplikat berdasarkan Link
    df_existing = pd.read_csv(OUTPUT_CSV, encoding="utf-8-sig")
    df_final    = pd.concat([df_existing, df], ignore_index=True)
    df_final    = df_final.drop_duplicates(subset=["Link"], keep="last")
    print(f"📊 Data lama: {len(df_existing)} | Baru: {len(df)} | Total: {len(df_final)}")
else:
    df_final = df
    print(f"📊 File baru dibuat: {len(df_final)} baris")

df_final.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
print(f"✅ CSV tersimpan: {OUTPUT_CSV}")


# ── Simpan JSON Lines (raw backup) ────────────────
with open(OUTPUT_JSONL, "a", encoding="utf-8") as f:
    for record in all_raw:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
print(f"✅ JSONL: {len(all_raw)} record tersimpan")

