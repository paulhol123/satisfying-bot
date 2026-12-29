# satisfying-bot

Erzeugt jeden Tag ein Video, veröffentlicht es als Instagram-Reel und zeigt die Reichweite auf einer eigenen Seite.

- **Startzeit ändern:** `.github/workflows/taeglich.yml`, Zeile mit `cron` (Angabe in UTC)
- **Sprache und Hashtags ändern:** `einstellungen.json` (`"de"` oder `"en"`)
- **Test ohne Veröffentlichung:** Actions → Tägliches Video → Run workflow, Haken bei „veröffentlichen“ weglassen
- **Pause:** Actions → Tägliches Video → `…` → Disable workflow

Der Instagram-Schlüssel gehört nur in Settings → Secrets and variables → Actions, Name `IG_TOKEN`. Nie in eine Datei schreiben.
Hinweis: Dieses Repository und das Dashboard sind öffentlich sichtbar.
