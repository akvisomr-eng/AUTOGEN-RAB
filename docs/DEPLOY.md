# Deploy AutoGen RAB — Web & Android

Aplikasi: server Python (`python/autogen/app/server.py`, CLI `autogen.cli serve`)
dengan UI statis di `python/autogen/app/static/`. Backend data: Supabase
(proyek `AUTOGEN-RAB`, ref `aijsrcgibjevyczcuhea`).

## 1. Deploy web (sekali klik, Render)

1. Push repo ini ke GitHub (`main`).
2. Di [render.com](https://render.com): **New → Blueprint**, pilih repo
   `akvisomr-eng/AUTOGEN-RAB`. Render membaca `render.yaml` di root:
   build `pip install -r python/requirements.txt`, start
   `cd python && python -m autogen.cli serve --host 0.0.0.0`,
   health check `/api/health`. Port dibaca dari env `PORT` (suntikan Render).
3. Di dashboard service → **Environment**, tambahkan rahasia:
   - `SUPABASE_PUBLISHABLE_KEY` = publishable key Supabase (jangan commit).
   - `SUPABASE_URL` sudah terisi dari blueprint.
4. Deploy. URL jadi `https://autogen-rab.onrender.com` (atau nama yang
   diberikan Render bila sudah dipakai orang lain).

Alternatif platform lain: repo ini punya `Dockerfile` dan `Procfile`
(jalan di Fly.io, Railway, Cloud Run, VPS). Jalankan lokal:

```powershell
docker build -t autogen-rab .
docker run -p 8080:8080 -e PORT=8080 autogen-rab
```

Catatan: filesystem ephemeral — berkas hasil ekspor/gambar ditulis ke
`out/` dan hilang bila instance restart. Data RAB aman di Supabase
setelah sinkron (`python tools/sync_supabase.py`).

## 2. Android — dua cara

### A. APK (WebView shell, `android-app/`)

Aplikasi Android asli (Java + WebView, tanpa dependensi eksternal) yang
memuat aplikasi web dari URL HTTPS. Bangun APK:

1. Sesuaikan `SERVER_URL` di
   `android-app/app/src/main/java/com/autogen/rab/MainActivity.java`
   dengan URL web hasil langkah 1.
2. Buka folder `android-app/` di Android Studio, atau via terminal
   (butuh JDK 17+ dan Android SDK):

   ```bash
   ./gradlew assembleDebug   # -> app/build/outputs/apk/debug/app-debug.apk
   ./gradlew assembleRelease # versi rilis (perlu signing keystore sendiri)
   ```

3. Salin APK ke ponsel, izinkan “install dari sumber tidak dikenal”,
   lalu pasang. Syarat: Android 8.0+ (API 26), butuh internet.

APK debug yang sudah jadi tersedia di Google Drive; tautan unduhnya ada di landing GitHub Pages (`index.html` di root repo). Berkas APK sengaja tidak disimpan di `hasil/`; bila tautan mati, bangun ulang dengan Android Studio atau `android-app/build-apk-manual.sh`.
Untuk Play Store perlu akun developer + signing keystore sendiri.

### B. PWA (tanpa APK)

UI web sudah installable: buka URL web di Chrome Android →
menu **“Tambahkan ke Layar Utama / Install aplikasi”**. Muncul ikon
“AutoGen RAB” seperti aplikasi biasa (manifest + service worker di
`python/autogen/app/static/`).

## 3. Verifikasi

- `GET /api/health` → `{"ok": true, ...}`
- `GET /api/supabase/status` → `ok: true` bila key terpasang
- CI GitHub (*Tes Python (pytest)*) harus hijau sebelum deploy.
