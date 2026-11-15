# Privacy and data handling

Not legal advice. If you share the app beyond yourself, have a lawyer read this, and publish a privacy policy that matches reality
(Play Store requires one; India's Digital Personal Data Protection Act 2023 applies to personal data you handle).

**What the app collects:** no account, no name, no email, no advertising or analytics SDKs, no crash reporting.
**Location:** optional. It is read on the phone to show your dot and centre the map. The app never sends it to the Atlas server and doesn't store it.
**Google Maps SDK:** draws the map and, like any Maps app, communicates with Google (map tiles, and your location if you enable the blue dot). Google's terms and privacy policy apply to that traffic; the Atlas server doesn't see it.
**The Atlas server:** receives ordinary web requests. Your hosting provider and Caddy keep access logs that contain IP addresses; set log retention to what you can justify (e.g. 14 days) and don't use the logs for anything else. The server holds no user data.
**On the phone:** the app caches the last map data and sources it downloaded (cache folder, cleared when you clear app storage).

**What the data contains:** aggregated counts per ward or police station. The pipeline refuses city-level rows, ward-level POCSO counts and hotspot files with personal columns.
Never add victim, complainant or suspect details, FIR numbers, addresses or names to any file in `data/`.

**Use limits to keep in the app and any listing:** statistics describe registered reports, not convictions; zones are about places, never communities or individuals;
the app doesn't predict whether anyone will commit a crime.
