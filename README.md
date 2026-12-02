# Sales Intelligence Platform

## Menjalankan aplikasi
1. Install Python 3.10 atau lebih baru.
2. Buka terminal di folder proyek.
3. Jalankan:
   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. Browser akan membuka aplikasi lokal.

## Login awal
- Username: `admin`
- Password: `ChangeMe123!`
- Username: `manager`
- Password: `ChangeMe123!`

Segera ubah kredensial sebelum dipakai. Untuk penggunaan tim secara online, aplikasi ini masih perlu deployment ke hosting, database PostgreSQL/Supabase, HTTPS, pengelolaan rahasia, dan penguatan autentikasi/otorisasi.

## Format data
Kolom wajib: date, customer, channel, product, category, sku, quantity, revenue.
Kolom opsional: target, salesperson.

Format tanggal disarankan YYYY-MM-DD. Revenue dan quantity harus berupa angka.

## Status
Ini adalah fondasi MVP yang dapat dijalankan dan diuji. Forecasting yang disertakan adalah baseline awal, bukan pengganti validasi model produksi. Prediction interval, AI generatif, multi-tenant team security, dan deployment cloud memerlukan konfigurasi/pengembangan lanjutan.
