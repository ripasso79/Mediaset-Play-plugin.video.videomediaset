# Mediaset Infinity for Kodi (plugin.video.videomediaset)
☕ **Support the project and keep the updates coming: [fuel me with a coffee!](https://ko-fi.com/ripasso)**


## What's new in 2.3.2
- Works on Kodi 22: fixed the crash when opening the add-on
- No longer depends on script.module.phate89; uses the new Kodi video info API
- Requires Kodi 19 or later. Tested on Kodi 21 and Kodi 22 (Piers).

## What's new in 2.3.1
- Main menu built from the Mediaset Infinity catalog, so new sections appear automatically
- Empty catalog blocks are checked and hidden (results cached for 12 hours)
- Programs with several seasons are split into season folders
- Episodes show the air date (YYYY-MM-DD) before the title; films keep their plain title
- Category lists show the program names (e.g. Daytime) instead of generic year folders
- Live channels fixed: select a channel to watch it live, use the context menu
  "Restart from the beginning" to watch the current program from the start
- Removed the "Separate live and restart" setting (no longer needed)

## What's new in 2.3.0
- TV code / QR sign-in: instead of username/password, the add-on now shows a QR code and a 6-character code; scan it with your phone (or open `mediasetinfinity.mediaset.it/tv`), confirm with your Mediaset Infinity account and the add-on remembers the session. No captcha, no password stored in the add-on. This is the same method used by the Mediaset Infinity Smart TV app. This fixes playback of DRM-protected content so full episodes play again.
- Removed the email/password settings: Mediaset login now requires a captcha and can no longer work from Kodi.
- If a video requires sign-in, the add-on offers it automatically.

## Installation
1. Download `plugin.video.videomediaset-2.3.2.zip` from the [Releases](https://github.com/Ripasso79/Mediaset-Play-plugin.video.videomediaset/releases) page.
2. In Kodi: Add-ons → Install from zip file (enable *Unknown sources* in the system settings first).
3. Restart Kodi after installing or updating, otherwise the previous version may stay in use.
4. from *Settings → Accedi a Mediaset Infinity* (or on the first video that requires sign-in), scan the QR code and confirm.
5. 
Requirements: Kodi 19 Matrix or later, *InputStream Adaptive* and Widevine (installable from the add-on settings).

## Issues
Open an [issue](https://github.com/Ripasso79/Mediaset-Play-plugin.video.videomediaset/issues) and attach the `kodi.log` lines containing `plugin.video.videomediaset`. 
The add-on log never contains passwords or tokens, but please check it anyway before posting.

## Credits
- [phate89](https://github.com/phate89) and aracnoz: original add-on
- [riccardosimo](https://github.com/riccardosimo): 2.2.x API fixes ([Issue #84 of original add-on](https://github.com/phate89/Mediaset-Play-plugin.video.videomediaset/issues/84))

Unofficial add-on, not affiliated with Mediaset / RTI. Released under the license in [LICENSE.txt](LICENSE.txt).
