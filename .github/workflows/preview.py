"""Linux/web UI preview for WindBro — fake data, no sign-in, no tunnel.

This exists so the interface can be seen, screenshotted and iterated on
without Windows: it skips the tray icon, DPAPI secrets, the sing-box
engine and every other Windows-only piece, and feeds the real skin
(`skin.Access`) a fake account and server list instead.

Run it:

    pip install flet==1.1.3 psutil Pillow
    python preview.py                 # http://127.0.0.1:8550
    python preview.py --state connected --tab servers

Options: --host, --port, --state {idle,connected},
         --tab {home,servers,data,settings}
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
import types

# Keep preview history/secrets out of the real app data folder.
os.environ.setdefault("PYACCESS_DATA_DIR",
                      os.path.join(tempfile.gettempdir(), "windbro-preview"))

try:
    import pystray  # noqa: F401
except ImportError:  # no tray on a headless Linux box; stubbed below anyway
    sys.modules["pystray"] = types.ModuleType("pystray")

import flet as ft

import skin
import ui
from windscribe_api import DataCenter, Location, ProxyCreds, Session


class _DummyTray:
    def __init__(self, *_args):
        self.icon = types.SimpleNamespace(notify=lambda *a: None)

    def stop(self):
        pass


ui.TrayIcon = _DummyTray


def _dc(i, city, nick=""):
    return DataCenter(id=i, city=city, nick=nick, pro_only=False, hosts=())


LOCATIONS = [
    Location(1, "Netherlands", "NL", False, (_dc(1, "Amsterdam"), _dc(2, "Rotterdam"))),
    Location(2, "Germany", "DE", False, (_dc(3, "Frankfurt"), _dc(4, "Berlin"))),
    Location(3, "United Kingdom", "GB", False, (_dc(5, "London"),)),
    Location(4, "France", "FR", False, (_dc(6, "Paris"),)),
    Location(5, "Norway", "NO", False, (_dc(7, "Oslo"),)),
    Location(6, "Switzerland", "CH", False, (_dc(8, "Zurich"),)),
    Location(7, "Romania", "RO", False, (_dc(9, "Bucharest"),)),
    Location(8, "Spain", "ES", False, (_dc(10, "Madrid"),)),
    Location(9, "Italy", "IT", False, (_dc(11, "Milan"),)),
    Location(10, "Poland", "PL", False, (_dc(12, "Warsaw"),)),
    Location(11, "Sweden", "SE", False, (_dc(13, "Stockholm"),)),
    Location(12, "US", "US", False, (_dc(14, "New York"), _dc(15, "Chicago"))),
    Location(13, "Canada", "CA", False, (_dc(16, "Toronto"),)),
    Location(14, "Japan", "JP", False, (_dc(17, "Tokyo"),)),
    Location(15, "Australia", "AU", False, (_dc(18, "Sydney"),)),
]
PINGS = {1: 143, 2: 151, 3: 139, 4: 146, 5: 155, 6: 139, 7: 139, 8: 154,
         9: 197, 10: 168, 11: 162, 12: 171, 13: 158, 14: 212, 15: 228,
         16: 205, 17: 264, 18: 312}


class Preview(skin.Access):
    """The real skin, with every Windows/engine touchpoint neutralised."""

    # Background loops that would touch the network or the engine.
    async def restore(self, _e=None):
        pass

    async def apply_icon(self):
        pass

    async def watch(self):
        pass

    async def count_data(self):
        pass

    async def pinger(self):
        pass

    async def refresh_account(self):
        pass  # fake account; never call the real Windscribe API

    def start_scan(self, _e=None):
        self.render_ranking()  # fake pings are already filled in

    async def ping_now(self, _e=None):
        if self.state == "connected":
            self.ping_value.value = "143 ms"
            self.ping_value.color = skin.GREEN
            self.page.update()

    # Simulated connection: same state changes, no tunnel.
    async def smart(self, _e=None):
        if self.state == "connected":
            self.set_state("idle")
        else:
            self.simulate_connected()

    async def connect(self, first=None, skip=None):
        if first:
            country, dc = first
            self.country.value = country
            self.country_changed()
            self.picked = True
            self.select(dc)
        self.simulate_connected()

    def simulate_connected(self):
        label = f"{self.country.value}, {self.selected.city}" if self.selected else "Preview"
        self.active = label
        self.set_state("connected", f"{label}\nPublic IP: 138.199.31.153")
        self.ping_value.value = "143 ms"
        self.ping_value.color = skin.GREEN
        self.down.value, self.up.value = "2.2 MB/s", "21.9 KB/s"
        # Seed a believable speed history so the graph has something to draw.
        import math
        self.speed_history = [
            ((2.0 + 0.55 * math.sin(i / 3.1) + 0.25 * math.sin(i / 1.3)) * 1024 ** 2,
             (18 + 9 * math.sin(i / 2.3 + 1)) * 1024)
            for i in range(48)]
        self.draw_speed_graph()
        self.down_total.value, self.up_total.value = "380 MB", "1.7 MB"
        self.page.update()

    async def sign_out(self, _e=None):
        self.set_state("idle")
        self.tab(0)

    async def reset_all(self, _e=None):
        self.set_state("idle", "Network reset (preview)")
        self.tab(0)


def make_app(state: str, tab: str):
    def app(page: ft.Page):
        page.title = "WindBro preview"
        preview = Preview(page)

        # Fake week of usage for the Data screen.
        today = time.time()
        preview.history["usage"] = {
            time.strftime("%Y-%m-%d", time.localtime(today - i * 86400)): value
            for i, value in enumerate(
                [520_300_000, 180_000_000, 240_000_000, 90_000_000,
                 310_000_000, 140_000_000, 60_000_000])
        }
        preview.history["fav"] = [5]  # London
        preview.history["worked"] = {"1": today}  # Amsterdam, for the Recent card

        sess = Session("preview", "mohsenbobo", False, "loc",
                       int(3.70 * 1024 ** 3), int(10 * 1024 ** 3), ())
        preview.signed_in(sess, ProxyCreds("preview", "preview"), LOCATIONS)
        preview.pings = dict(PINGS)
        preview.scanning = False
        preview.scanned = len(PINGS)
        preview.render_ranking()

        if state == "connected":
            preview.simulate_connected()
        elif state == "connecting":
            preview.set_state("connecting", "Connecting to Netherlands, Amsterdam…")
        preview.tab({"home": 0, "servers": 1, "data": 2, "settings": 3}[tab])
        page.update()

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8550)
    parser.add_argument("--state", choices=("idle", "connecting", "connected"), default="idle")
    parser.add_argument("--tab", choices=("home", "servers", "data", "settings"),
                        default="home")
    parser.add_argument("--desktop", action="store_true",
                        help="open a desktop window instead of serving the web preview")
    args = parser.parse_args()
    print(f"WindBro preview: http://{args.host}:{args.port} "
          f"(state={args.state}, tab={args.tab})")
    if args.desktop:
        ft.run(make_app(args.state, args.tab))
    else:
        ft.run(make_app(args.state, args.tab), view=ft.AppView.WEB_BROWSER,
               host=args.host, port=args.port)


if __name__ == "__main__":
    main()
