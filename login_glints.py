# login_glints.py
from playwright.sync_api import sync_playwright

def save_session():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("Membuka Glints...")
        page.goto("https://glints.com/id")

        # Biarkan browser tetap terbuka, login manual
        print("\n" + "="*50)
        print("Silakan LOGIN MANUAL di browser yang terbuka.")
        print("Setelah berhasil login, kembali ke sini dan")
        print("tekan ENTER untuk menyimpan session.")
        print("="*50 + "\n")
        input("Tekan ENTER setelah login...")

        # Simpan session ke file
        context.storage_state(path="glints_session.json")
        print("✅ Session tersimpan di glints_session.json")

        browser.close()

save_session()