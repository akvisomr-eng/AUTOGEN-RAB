#!/usr/bin/env bash
# Bangun APK debug tanpa Gradle (aapt2 + javac + d8 + apksigner).
# Butuh: Android SDK build-tools 34 + platform 34 (env ANDROID_HOME),
# javac apa pun yang mendukung --release 11 (JDK 11+), keytool.
# Hasil: app/build/manual/app-debug.apk (debug-signed, untuk sideload).
set -euo pipefail
cd "$(dirname "$0")"
APP_DIR="$PWD"

SDK="${ANDROID_HOME:-$HOME/android-sdk}"
BT="$SDK/build-tools/34.0.0"
AJ="$SDK/platforms/android-34/android.jar"
OUT="app/build/manual"
rm -rf "$OUT"
mkdir -p "$OUT/classes" "$OUT/dex"

# aapt2 versi lama menuntut atribut package pada manifest.
sed 's/<manifest /<manifest package="com.autogen.rab" /' \
    app/src/main/AndroidManifest.xml > "$OUT/AndroidManifest.xml"

"$BT/aapt2" compile --dir app/src/main/res -o "$OUT/res.zip"
"$BT/aapt2" link -o "$OUT/unsigned.apk" -I "$AJ" \
    --manifest "$OUT/AndroidManifest.xml" \
    --min-sdk-version 26 --target-sdk-version 34 \
    --version-code 1 --version-name 1.0 "$OUT/res.zip"

javac -encoding UTF-8 --release 11 -cp "$AJ" -d "$OUT/classes" \
    app/src/main/java/com/autogen/rab/MainActivity.java
"$BT/d8" --output "$OUT/dex" --lib "$AJ" \
    $(find "$OUT/classes" -name '*.class')
(cd "$APP_DIR/$OUT/dex" && "$BT/aapt" add "$APP_DIR/$OUT/unsigned.apk" classes.dex >/dev/null)

"$BT/zipalign" -f 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
if [ ! -f "$OUT/debug.keystore" ]; then
  keytool -genkeypair -keystore "$OUT/debug.keystore" \
    -alias androiddebugkey -storepass android -keypass android \
    -dname "CN=Android Debug,O=Android,C=US" -keyalg RSA -keysize 2048 \
    -validity 10000 >/dev/null 2>&1
fi
"$BT/apksigner" sign --ks "$OUT/debug.keystore" \
    --ks-pass pass:android --key-pass pass:android \
    --out "$OUT/app-debug.apk" "$OUT/aligned.apk"
echo "APK: $OUT/app-debug.apk"
