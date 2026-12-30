# WindBro Enhanced Edition

An unofficial Windows client that routes your PC's traffic through Windscribe HTTPS proxy servers using your own Windscribe account.

This fork focuses on improving proxy connectivity
## Screenshots

| Home | Servers | Data Usage | Settings |
|:---:|:---:|:---:|:---:|
| ![Home](docs/home.png) | ![Servers](docs/servers.png) | ![Data](docs/data.png) | ![Settings](docs/settings.png) |

## What Makes This Version Work

## What Makes This Version Different

This fork started with a simple problem: the original application was not connecting successfully on my network.

With help from Claude, I investigated the connection issue and modified the TLS fingerprint to make the connection behave more like a Chrome browser.

**That change made the connection work on my network.**

### 1. TLS Fingerprint Modification

- Modified the TLS fingerprint to imitate Chrome's TLS characteristics.
- Improved compatibility with networks where the original TLS connection was failing.
- This was the key change that allowed the application to connect successfully in my testing.

### 2. Visual Improvements

- Redesigned the application interface.
- Improved the layout, spacing, colours, and overall appearance.
- Updated the Home, Servers, Data Usage, and Settings screens.
- Added a more modern dark interface with green accents.
- Home always shows the protection status in words, with an explicit
  Connect/Disconnect button (tapping the WIND logo still works too).
- Servers is a searchable list: one tap connects, favourites pin to the
  top, and "Connect to fastest server" picks the lowest measured ping.
- Data usage bar shows how much plan data is left, and Settings gained
  confirmations for Reset network / Sign out plus a Quit option.

## UI Preview (Linux / web, no Windows needed)

To see and screenshot the interface without Windows, a Windscribe
account, or the tunnel engine, run the preview with fake data:

```
pip install flet==1.1.3 psutil Pillow
python preview.py                          # http://127.0.0.1:8550
python preview.py --state connected --tab servers
python preview.py --desktop                # desktop window instead
```

### Credits

- Technical troubleshooting and development assistance: Claude AI.
- [Original WindBro](https://github.com/rasool-mrr/windbro)
- [Access](https://github.com/acylicide/access)
- [sing-box](https://github.com/SagerNet/sing-box)

Licensed under **GPL-3.0-or-later**. See [LICENSE](LICENSE) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for details.

This is an unofficial community project and is not affiliated with or endorsed by Windscribe.
