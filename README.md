# WindBro Edition

An unofficial Windows client that sends your PC's traffic through Windscribe's HTTPS proxy servers,
using your own Windscribe account. It is built for networks that block standard VPN connections.

## Setup (Windows 10/11 64-bit, Python 3.10+)
1. Click **Code > Download ZIP** and extract it.
2. In that folder run `python -m pip install -r requirements.txt`
3. Double-click `PyAccess.pyw` and approve the admin prompt. The app offers to download sing-box.
4. Sign in, then tap **WIND** to connect.

## Limits
- TCP only: UDP (many games and calls) is blocked while connected.
- Other Python programs on your PC are **not** tunnelled and show your real IP.
- Connections opened before you connect may stay outside the tunnel. Restart those apps.
- It uses Windscribe's private API, so it can stop working, and Windscribe's terms may restrict it.
- No warranty. Don't rely on it where a leak could put you in danger.

## Credits and licence
Based on [WindBro](https://github.com/rasool-mrr/windbro) and
[Access](https://github.com/acylicide/access) (design, ping method and flags).
GPL-3.0-or-later, see [LICENSE](LICENSE). Not affiliated with Windscribe or sing-box.
