# Get an APK without installing Android Studio (GitHub Actions)

You need a (private) GitHub account, a computer with Java for `keytool`, and a Google Maps SDK key. Untested end to end.

1. Create the signing key once, and back it up somewhere safe (lose it and you can't update the app):
   `keytool -genkeypair -v -keystore atlas-release.jks -alias atlas -keyalg RSA -keysize 2048 -validity 10000`
   Then print it as text: `base64 -w0 atlas-release.jks` (on Mac: `base64 -i atlas-release.jks`).
2. Create a **private** repository and push this project to it (branch `main`). `.gitignore` keeps keys out of git; check that no `.jks` or `local.properties` is staged.
3. Repository > Settings > Secrets and variables > Actions > New repository secret. Add:
   `KEYSTORE_BASE64` (the text from step 1), `KEYSTORE_PASSWORD`, `KEY_ALIAS` (atlas), `KEY_PASSWORD`,
   `MAPS_API_KEY`, `API_BASE_URL` (your https server).
4. Actions tab > build > Run workflow. It runs the backend tests, then builds and signs the APK.
5. When it finishes, open the run and download the artifact `bengaluru-safety-atlas-apk`, unzip it, send `app-release.apk` to your phone and install it.
6. If the build fails, open the failing step and paste the error to me; first builds of uncompiled code usually need a few fixes.

Updating: raise `versionCode` in `android/app/build.gradle.kts`, push, download the new APK, install over the old one (same key).
Restrict the Maps key in Google Cloud to package `app.safetyatlas` and your key's SHA-1 (`keytool -list -v -keystore atlas-release.jks`).
