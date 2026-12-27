# Mediaset Infinity per Kodi (plugin.video.videomediaset)


> ☕ **Supporta il progetto**
> Se il plugin ti è utile, puoi offrirmi un caffè su [paypal.me/lucabegnini](https://paypal.me/lucabegnini)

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

## Credits
- [phate89](https://github.com/phate89) and aracnoz: original add-on
- [riccardosimo](https://github.com/riccardosimo): 2.2.x API fixes ([#84](https://github.com/phate89/Mediaset-Play-plugin.video.videomediaset/issues/84))
- [LucaBegnini](https://github.com/LucaBegnini): 2.3.0, TV code / QR sign-in and DRM playback fix

Unofficial add-on, not affiliated with Mediaset / RTI. Released under the license in [LICENSE.txt](LICENSE.txt).
