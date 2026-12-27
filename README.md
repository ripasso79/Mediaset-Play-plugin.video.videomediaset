# Mediaset Infinity per Kodi (plugin.video.videomediaset)

[\![Dona con PayPal / Donate with PayPal](https://img.shields.io/badge/Dona%20%2F%20Donate-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/lucabegnini)

Se il plugin ti è utile, puoi offrirmi un caffè ☕ · If you find this add-on useful, you can buy me a coffee ☕

🇮🇹 [Italiano](#italiano) · 🇬🇧 [English](#english)

Fork del plugin di [phate89](https://github.com/phate89/Mediaset-Play-plugin.video.videomediaset), aggiornato per funzionare di nuovo con Mediaset Infinity.

---

## Italiano

### Novità della 2.3.0
- **Accesso con codice TV / QR**, come l'app Mediaset Infinity per Smart TV: Kodi mostra un codice QR e un codice di 6 caratteri; lo inquadri con il telefono (oppure apri `mediasetinfinity.mediaset.it/tv`), confermi con il tuo account e il plugin ricorda l'accesso. Niente captcha, nessuna password salvata nel plugin.
- **Riproduzione dei contenuti protetti (DRM) sistemata**: le puntate intere tornano a funzionare.
- Rimossi email e password dalle impostazioni: il login Mediaset ora richiede il captcha e non può più funzionare da Kodi.
- Se un video richiede l'accesso, il plugin lo propone in automatico.

### Installazione
1. Scarica `plugin.video.videomediaset-2.3.0.zip` dalla pagina [Releases](https://github.com/LucaBegnini/Mediaset-Play-plugin.video.videomediaset/releases).
2. In Kodi: **Add-on → Installa da file zip** (abilita prima *Sorgenti sconosciute* nelle impostazioni di sistema).
3. **Riavvia Kodi** dopo l'installazione o l'aggiornamento, altrimenti può restare in uso la versione precedente.
4. Al primo video che richiede l'accesso (o da *Impostazioni → Accedi a Mediaset Infinity*) inquadra il QR e conferma.

Requisiti: Kodi 19 Matrix o successivo, *InputStream Adaptive* e Widevine (installabile dalle impostazioni del plugin).

### Problemi
Apri una [issue](https://github.com/LucaBegnini/Mediaset-Play-plugin.video.videomediaset/issues) allegando le righe del `kodi.log` che contengono `plugin.video.videomediaset`. Il log del plugin non contiene password né token, ma controllalo comunque prima di pubblicarlo.

---

## English

### What's new in 2.3.0
- **TV code / QR sign-in**, the same method used by the Mediaset Infinity Smart TV app: Kodi shows a QR code and a 6-character code; scan it with your phone (or open `mediasetinfinity.mediaset.it/tv`), confirm with your account and the add-on remembers the session. No captcha, no password stored in the add-on.
- **Fixed playback of DRM-protected content**: full episodes play again.
- Removed the email/password settings: Mediaset login now requires a captcha and can no longer work from Kodi.
- If a video requires sign-in, the add-on offers it automatically.

### Installation
1. Download `plugin.video.videomediaset-2.3.0.zip` from the [Releases](https://github.com/LucaBegnini/Mediaset-Play-plugin.video.videomediaset/releases) page.
2. In Kodi: **Add-ons → Install from zip file** (enable *Unknown sources* in the system settings first).
3. **Restart Kodi** after installing or updating, otherwise the previous version may stay in use.
4. On the first video that needs it (or from *Settings → Accedi a Mediaset Infinity*), scan the QR code and confirm.

Requirements: Kodi 19 Matrix or later, *InputStream Adaptive* and Widevine (installable from the add-on settings).

### Issues
Open an [issue](https://github.com/LucaBegnini/Mediaset-Play-plugin.video.videomediaset/issues) and attach the `kodi.log` lines containing `plugin.video.videomediaset`. The add-on never logs passwords or tokens, but please check the log before posting it.

---

## Credits
- [phate89](https://github.com/phate89) and aracnoz: original add-on
- [riccardosimo](https://github.com/riccardosimo): 2.2.x API fixes ([#84](https://github.com/phate89/Mediaset-Play-plugin.video.videomediaset/issues/84))
- [LucaBegnini](https://github.com/LucaBegnini): 2.3.0, TV code / QR sign-in and DRM playback fix

Unofficial add-on, not affiliated with Mediaset / RTI. Released under the license in [LICENSE.txt](LICENSE.txt).
