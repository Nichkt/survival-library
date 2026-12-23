# Field notes: Offline survival guides

Android package: `com.nicholaston.fieldnotes`. The launcher and in-app name are exactly **Field notes: Offline survival guides**. Google Play limits the store title to 30 characters; the proposed listing title is **Field notes: Survival guides** (28 characters), with the exact name in the short description.

## Build

Install JDK 17 and Android SDK platform 36 (build tools 36.0.0). Set `ANDROID_HOME` or create an ignored `android/local.properties` with your SDK path. The project uses Gradle 8.11.1 and Android Gradle Plugin 8.9.1.

```powershell
python android/sync_assets.py
npm run test:android
android\gradlew.bat -p android assembleDebug lintDebug
android\gradlew.bat -p android bundleRelease
```

On Linux/macOS, run `bash android/gradlew -p android assembleDebug lintDebug` and `bash android/gradlew -p android bundleRelease`.

`sync_assets.py` runs automatically before Android builds. It copies only bundled public resources and PDFs, filters local-only catalog entries, remaps search positions, and never includes the website ZIP or private originals. The generated `android/app/src/main/assets` directory is ignored. The APK is `android/app/build/outputs/apk/debug/app-debug.apk`; the release AAB is `android/app/build/outputs/bundle/release/app-release.aab`.

## Release signing

The repository does not include signing keys or passwords. For a Play upload, configure an ignored `android/keystore.properties` file with these entries, or supply the matching `FIELDNOTES_*` environment variables:

```properties
keystore.path=/absolute/path/to/upload.jks
keystore.password=YOUR_PRIVATE_PASSWORD
key.alias=fieldnotes-upload
key.password=YOUR_PRIVATE_PASSWORD
```

The corresponding environment names are `FIELDNOTES_KEYSTORE_PATH`, `FIELDNOTES_KEYSTORE_PASSWORD`, `FIELDNOTES_KEY_ALIAS`, and `FIELDNOTES_KEY_PASSWORD`. Use an upload key separate from the app-signing key managed by Play. Back up the keystore and credentials privately; do not commit them. Without a signing configuration, Gradle can still produce an unsigned AAB for CI verification, but it is not a Play upload artifact.

## Play listing

- App: free, Books & Reference, English (United States), package `com.nicholaston.fieldnotes`.
- The proposed store title, descriptions, and content notes are in `store/listing.md`.
- Privacy policy: `https://nichkt.github.io/survival-library/privacy.html`.
- Store graphics: `store/icon.png` (512 x 512) and `store/feature.png` (1024 x 500). Regenerate with `python -m pip install -r android/store/requirements.txt` and `python android/store/render_graphics.py`.
- Phone screenshots: `store/screenshots/` (1080 x 1920).
- Upload the signed AAB to Play Console, complete the store listing and Data safety declaration (no data collected or shared), and review the target audience, content rating, and app-access declarations. The app does not require login or special access.
- The account in this project has a 2017 app, so it predates Google's 13 November 2023 testing cutoff; if Play instead asks for testing, follow the account's dashboard and use 12 continuously opted-in testers for 14 days.
