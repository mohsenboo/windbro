"""Access-style look on top of the current WindBro screens."""
import asyncio
import socket
import struct
import time
from base64 import b64decode

import flet as ft
import flet.canvas as cv

import modern
import ui
from flags import PNG
from net_utils import resolve_one

CLEAR = ft.Colors.TRANSPARENT
SOFT = "#B9B3C9"


def backdrop(glow):
    return ft.RadialGradient(center=ft.Alignment(0, -0.55), radius=1.0,
                             colors=[glow, "#17151C", "#111014"])


TEAL, LIME = "#2DD4BF", "#B7E04A"


def parse_speed(text: str) -> float:
    """'5.2 MB/s' -> bytes per second, for the speed graph."""
    try:
        value, unit = (text or "").split()
        return float(value) * {"B/s": 1, "KB/s": 1024, "MB/s": 1024 ** 2,
                               "GB/s": 1024 ** 3}[unit]
    except (ValueError, KeyError):
        return 0.0


def ping_colour(ms):
    return "#4ADE9B" if ms < 150 else "#E5B454" if ms < 300 else "#F0718A"


_adapter = {"tunnel": False, "index": None}  # the real network card, noted while disconnected


def _connect_ms(address):
    """Time of one TCP connect to port 443, as in Access's LatencyProbe.cs."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(2.0)
        try:
            if _adapter["tunnel"]:
                if _adapter["index"] is None:
                    return None  # would only measure the tunnel itself
                s.setsockopt(socket.IPPROTO_IP, 31, struct.pack("!I", _adapter["index"]))  # IP_UNICAST_IF
            start = time.perf_counter()
            s.connect((address, 443))
            return max(1, round((time.perf_counter() - start) * 1000))
        except OSError:
            return None


def _host_ms(host):
    address = resolve_one(host)
    best = _connect_ms(address) if address else None
    if best is None:
        return None  # unreachable: don't wait for more timeouts
    return min(ms for ms in (best, _connect_ms(address), _connect_ms(address)) if ms)


async def access_ping(hostnames):
    found = await asyncio.gather(*(asyncio.to_thread(_host_ms, h) for h in hostnames))
    return min((ms for ms in found if ms), default=None)


ui.best_latency_async = access_ping  # the scan now measures the Access way


def note_adapter():
    try:
        import ctypes
        index = ctypes.c_ulong()
        target = struct.unpack("=I", socket.inet_aton("1.1.1.1"))[0]
        if ctypes.windll.iphlpapi.GetBestInterface(target, ctypes.byref(index)) == 0:
            _adapter["index"] = index.value
    except (AttributeError, OSError):
        pass


FILL, MUTED, GREEN = "#12FFFFFF", "#A8A2B8", "#4ADE9B"

# Bundled Manrope (fonts/Manrope.ttf, OFL) - mohi's pick: rounded, geometric,
# matches the liquid-glass UI, and looks the same on every PC instead of
# depending on which Segoe UI a Windows install happens to have.
# WINDBRO_FONT=Inter switches to the bundled SF Pro-like alternative.
import os as _os
DISPLAY_FONT = TEXT_FONT = _os.environ.get("WINDBRO_FONT", "Manrope")
FONT_FALLBACK = ["Segoe UI Variable Text", "Segoe UI", "Arial"]


def glass_gradient():
    """Frosted-glass fill: brighter at the top-left, like light catching an edge."""
    return ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                             colors=["#2BFFFFFF", "#12FFFFFF", "#0AFFFFFF"])


def panel(content, **kw):
    kw.setdefault("gradient", glass_gradient())
    kw.setdefault("border", ft.Border.all(1, "#2EFFFFFF"))
    kw.setdefault("blur", 14)
    kw.setdefault("shadow", ft.BoxShadow(blur_radius=24, color="#4D000000",
                                         offset=ft.Offset(0, 8)))
    kw.setdefault("border_radius", 20)
    kw.setdefault("padding", 16)
    return ft.Container(content, **kw)


def label(text):
    return ft.Text(text, size=12, color=MUTED, font_family=TEXT_FONT)


def number(text):
    return ft.Text(text, size=24, weight=ft.FontWeight.W_600, color="#FFFFFF",
                   font_family=DISPLAY_FONT,
                   style=ft.TextStyle(letter_spacing=-0.5,
                                      font_family_fallback=FONT_FALLBACK))


def heading(text):
    return ft.Text(text, size=22, weight=ft.FontWeight.W_600, color="#FFFFFF",
                   font_family=DISPLAY_FONT,
                   style=ft.TextStyle(letter_spacing=-0.4,
                                      font_family_fallback=FONT_FALLBACK))


def pill_style(bgcolor, colour):
    return ft.ButtonStyle(
        bgcolor=bgcolor, color=colour,
        shape=ft.RoundedRectangleBorder(radius=999),
        text_style=ft.TextStyle(font_family=TEXT_FONT, size=15,
                                weight=ft.FontWeight.W_600,
                                font_family_fallback=FONT_FALLBACK))


def gigabytes(n):
    return f"{n / 1024 ** 3:.2f} GB"  # 1024-based, so a 10 GB plan reads as 10 GB


CODES = {}  # country name -> code, filled from Windscribe's server list


def real_flag(country, w=28, h=20):
    data = PNG.get(CODES.get(country, ""))
    if not data:
        return ft.Icon(ft.Icons.PUBLIC, size=h, color=MUTED)
    return ft.Image(src=b64decode(data), width=w, height=h, fit=ft.BoxFit.FILL)


modern.flag = real_flag  # every screen uses these


class Access(modern.Zed):
    def build(self) -> None:
        super().build()
        page, win = self.page, self.page.window
        from pathlib import Path as _Path
        _fonts = _Path(__file__).resolve().parent / "fonts"
        page.fonts = {name: str(_fonts / f"{name}.ttf")
                      for name in ("Inter", "Manrope")
                      if (_fonts / f"{name}.ttf").is_file()}
        if page.theme is not None:
            page.theme.font_family = TEXT_FONT
        if page.dark_theme is not None:
            page.dark_theme.font_family = TEXT_FONT
        win.frameless, win.resizable = True, True
        win.bgcolor = page.bgcolor = CLEAR
        win.min_width, win.min_height = 390, 700

        def icon(name, tip, click):
            return ft.IconButton(name, tooltip=tip, icon_size=18, icon_color=SOFT, on_click=click)

        bar = ft.Row([
            ft.WindowDragArea(ft.Container(height=36), expand=True),
            icon(ft.Icons.REMOVE, "Minimise", self.minimise),
            icon(ft.Icons.CLOSE, "Hide to tray", self.hide)], spacing=0)

        _, _, orb, timer_row, info, download, card, meters = self.main.controls
        # The protection status is always visible; colour/glow alone is not enough.
        self.title.size, self.title.text_align = 21, ft.TextAlign.CENTER
        self.title.weight, self.title.font_family = ft.FontWeight.W_600, DISPLAY_FONT
        self.title.style = ft.TextStyle(letter_spacing=-0.6,
                                        font_family_fallback=FONT_FALLBACK)
        info.text_align = ft.TextAlign.CENTER
        info.size, info.color, info.font_family = 13, MUTED, TEXT_FONT
        self.speed_history = []  # (download, upload) bytes/sec, last ~48s
        self.speed_canvas = cv.Canvas([], width=320, height=36)
        for value in (self.down, self.up):
            value.size, value.color = 15, "#FFFFFF"
            value.weight, value.font_family = ft.FontWeight.W_600, TEXT_FONT
        for value in (self.down_total, self.up_total):
            value.size, value.color = 13, "#FFFFFF"
            value.weight, value.font_family = ft.FontWeight.W_600, TEXT_FONT
        self.ip_value.size, self.ip_value.color = 12, MUTED
        self.ping_value.size = 13

        def speed_row(colour, name, value):
            return ft.Row([ft.Container(width=8, height=8, border_radius=4,
                                        bgcolor=colour),
                           ft.Text(name, size=13, color="#E8E4F2", expand=True,
                                   font_family=TEXT_FONT),
                           value], spacing=8,
                          vertical_alignment=ft.CrossAxisAlignment.CENTER)

        def total_cell(colour, arrow, value):
            return ft.Row([ft.Container(width=8, height=8, border_radius=4,
                                        bgcolor=colour),
                           ft.Text(arrow, size=12, color=MUTED), value],
                          tight=True, spacing=6,
                          vertical_alignment=ft.CrossAxisAlignment.CENTER)

        speed_card = panel(ft.Column([
            ft.Row([ft.Text("Current speed", size=15, weight=ft.FontWeight.W_600,
                            color="#FFFFFF", font_family=DISPLAY_FONT, expand=True),
                    ft.TextButton("Test", icon=ft.Icons.REFRESH,
                                  on_click=self.ping_now)],
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Row([self.speed_canvas], alignment=ft.MainAxisAlignment.CENTER),
            speed_row(TEAL, "Download", self.down),
            speed_row(LIME, "Upload", self.up),
            ft.Divider(height=6, color="#1FFFFFFF"),
            ft.Row([ft.Text("Total traffic", size=13, weight=ft.FontWeight.W_600,
                            color="#FFFFFF", font_family=TEXT_FONT, expand=True),
                    total_cell(TEAL, "↓", self.down_total),
                    total_cell(LIME, "↑", self.up_total)], spacing=14,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Divider(height=6, color="#1FFFFFFF"),
            ft.Row([self.flag_small, self.ip_value, ft.Container(expand=True),
                    ft.Text("Ping", size=12, color=MUTED), self.ping_value],
                   spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ], spacing=3), padding=ft.Padding(left=16, top=8, right=16, bottom=10),
            border_radius=24)
        self.stats = ft.Column([speed_card], spacing=8, visible=False)
        self.draw_speed_graph()
        page.run_task(self.speed_graph_loop)

        self.button.width, self.button.height = None, 48
        self.button.style = pill_style("#F2F2F2", "#111014")
        self.button.bgcolor, self.button.color = "#F2F2F2", "#111014"
        self.button.tooltip = "Connect or disconnect"

        self.bar_flag = ft.Container(width=26, height=18, border_radius=4,
                                     clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
        self.bar_ping = ft.Text(size=12)
        self.server_name.color, self.server_name.size = "#FFFFFF", 14
        self.server_name.expand, self.server_name.max_lines = True, 1
        server = ft.Container(
            ft.Row([self.bar_flag, self.server_name, self.bar_ping,
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=MUTED)], spacing=10),
            padding=16, border_radius=18, bgcolor="#14FFFFFF", ink=True,
            on_click=lambda _e: self.tab(1))

        # Slightly smaller hero so status + an explicit Connect button fit without clipping.
        self.logo.width, self.logo.height, orb.width, orb.height = 262, 112, 330, 150
        # Custom WIND hero (assets/): silver still when idle, animated wind
        # motion when connected. WINDBRO_LOGO=2 picks the chrome-currents cut.
        from pathlib import Path as _P
        _assets = _P(__file__).resolve().parent / "assets"
        _variant = _os.environ.get("WINDBRO_LOGO", "1")
        def _load(name, fallback):
            f = _assets / name
            return f.read_bytes() if f.is_file() else fallback
        self._wind_off = _load("wind_off.png", modern.WIND_OFF)
        self._wind_on = _load(f"wind_on_{_variant}.gif", modern.WIND_ON)
        self.logo.src = self._wind_off
        self.halo_logo = ft.Image(src=self._wind_on, width=282, height=120, fit=ft.BoxFit.CONTAIN,
                                  animate_opacity=900, opacity=0)
        frost = ft.Container(width=330, height=150, blur=16)
        centre = ft.Container(self.halo_logo, width=330, height=150, alignment=ft.Alignment.CENTER)
        stage = ft.Container(ft.Stack([centre, frost, orb], width=330, height=150),
                             alignment=ft.Alignment.CENTER)

        self.level, self.index = None, 0  # kept for older callers; the list is flat now
        self.order = "ping"
        self._server_signature = None
        self._ping_texts = {}
        self._scan_order = []
        self.sort_btn = ft.TextButton("Ping", icon=ft.Icons.SWAP_VERT, tooltip="Sort by ping or A–Z",
                                      on_click=self.change_order)
        self.wheel_title = heading("Servers")
        top = ft.Row([self.wheel_title, ft.Container(expand=True), self.sort_btn,
                      ft.IconButton(ft.Icons.REFRESH, tooltip="Ping servers again", icon_size=18,
                                    on_click=self.start_scan)])
        # Reuse the search field from the earlier layer, restyled to match this skin.
        self.search.width, self.search.filled = None, True
        self.search.border = ft.OutlineInputBorder(
            border_radius=18, side=ft.BorderSide(0, CLEAR))
        self.search.fill_color, self.search.border_radius = FILL, 18
        self.search.hint_text = "Search country or city"
        self.fastest_label = ft.Text("Checking servers…", size=12, color=MUTED)
        self.fastest_btn = panel(
            ft.Row([ft.Icon(ft.Icons.BOLT, size=20, color=GREEN),
                    ft.Column([ft.Text("Connect to fastest server", size=14,
                                       weight=ft.FontWeight.W_600),
                               self.fastest_label], spacing=0, expand=True),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=MUTED)], spacing=12),
            ink=True, on_click=self.connect_fastest)
        self.scan_status = ft.Text("Tap a server to connect.", size=12, color=MUTED)
        self.server_list = ft.ListView(expand=True, spacing=8,
                                       padding=ft.Padding(bottom=8))
        # Recent connection, like NordVPN/ExpressVPN: one tap back to what worked.
        self.recent_label = ft.Text("", size=12, color=MUTED)
        self.recent_btn = panel(
            ft.Row([ft.Icon(ft.Icons.HISTORY, size=20, color=MUTED),
                    ft.Column([ft.Text("Recent", size=14, weight=ft.FontWeight.W_600),
                               self.recent_label], spacing=0, expand=True),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=MUTED)], spacing=12),
            ink=True, on_click=self.tap_server, visible=False)
        self.ranking.controls = [top, self.search, self.fastest_btn, self.recent_btn,
                                 self.scan_status,
                                 self.server_list]
        self.ranking.scroll = None
        self.ranking.spacing = 10
        self.ranking.horizontal_alignment = ft.CrossAxisAlignment.STRETCH

        self.status_dot = ft.Container(width=10, height=10, border_radius=5,
                                       bgcolor="#FFFFFF")
        self.status_pill = ft.Container(
            ft.Row([self.status_dot, self.title], tight=True, spacing=10,
                   alignment=ft.MainAxisAlignment.CENTER,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.Padding(left=20, top=9, right=22, bottom=9),
            border_radius=999, gradient=glass_gradient(),
            border=ft.Border.all(1, "#2EFFFFFF"), blur=14,
            shadow=ft.BoxShadow(blur_radius=24, color="#4D000000",
                                offset=ft.Offset(0, 8)))
        self.status_row = ft.Row([self.status_pill],
                                 alignment=ft.MainAxisAlignment.CENTER)
        self.main.controls = [ft.Container(expand=True), self.status_row, info, stage, timer_row,
                              download, ft.Container(expand=True), server, self.button, self.stats]
        orb.animate_offset = ft.Animation(220, ft.AnimationCurve.EASE_OUT)
        self.stats.animate_offset = ft.Animation(550, ft.AnimationCurve.EASE_OUT_CUBIC)
        self.main.scroll = None  # expand spacers need a bounded height
        self.main.spacing = 6
        self.main.horizontal_alignment = ft.CrossAxisAlignment.STRETCH

        # one glass card style everywhere
        for box in (server,):
            box.gradient, box.border, box.blur = (glass_gradient(),
                                                  ft.Border.all(1, "#2EFFFFFF"), 14)
            box.bgcolor, box.border_radius = None, 20
            box.shadow = ft.BoxShadow(blur_radius=24, color="#4D000000",
                                      offset=ft.Offset(0, 8))
        self.title.visible = True
        self.timer.size, self.timer.font_family, self.timer.value = 14, "Consolas", "00:00"
        self.clock = ft.Row([ft.Container(ft.Row(
            [ft.Container(width=8, height=8, border_radius=4, bgcolor=GREEN), self.timer], tight=True, spacing=8),
            bgcolor=FILL, border_radius=20, padding=ft.Padding(left=14, top=6, right=14, bottom=6))],
            alignment=ft.MainAxisAlignment.CENTER, visible=False)
        self.main.controls[self.main.controls.index(timer_row)] = self.clock

        def action(icon_name, text, click, colour="#FFFFFF"):
            return panel(ft.Row([ft.Icon(icon_name, size=20, color=colour),
                                ft.Text(text, size=14, color=colour, expand=True),
                                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=MUTED)], spacing=12),
                        ink=True, on_click=click)

        self.profile_name.size, self.profile_name.color = 17, "#FFFFFF"
        self.profile_name.font_family = DISPLAY_FONT
        self.profile_plan.size, self.profile_plan.color = 12, MUTED
        self.profile_data.size, self.profile_data.color = 14, "#FFFFFF"
        self.profile.controls = [
            heading("Settings"),
            panel(ft.Row([ft.Icon(ft.Icons.ACCOUNT_CIRCLE, size=44, color=GREEN),
                         ft.Column([self.profile_name, self.profile_plan], spacing=0)], spacing=12)),
            panel(ft.Column([label("Data on your Windscribe plan"), self.profile_data], spacing=4)),
            action(ft.Icons.RESTART_ALT, "Reset network", self.confirm_reset),
            action(ft.Icons.LOGOUT, "Sign out", self.confirm_sign_out, "#F0718A"),
            action(ft.Icons.POWER_SETTINGS_NEW, "Quit WindBro", self.confirm_quit),
            panel(ft.Column([
                label("About"),
                ft.Text("WindBro is an unofficial community client and is not affiliated "
                        "with Windscribe.", size=12, color=MUTED),
                ft.Text("Closing the window hides WindBro to the system tray. "
                        "Use Quit WindBro above to exit completely.", size=12, color=MUTED),
                ft.Text("TCP only: games and calls (UDP) are blocked while connected.",
                        size=12, color=MUTED)], spacing=6))]
        for view in (self.profile, self.data_view):
            view.horizontal_alignment, view.spacing = ft.CrossAxisAlignment.STRETCH, 10
            view.scroll = ft.ScrollMode.AUTO

        def choice(text, click, main=False):
            return ft.Container(ft.Text(text, size=14, color="#111014" if main else "#FFFFFF",
                                        weight=ft.FontWeight.W_600),
                                height=44, border_radius=22, alignment=ft.Alignment.CENTER, ink=True,
                                bgcolor="#F2F2F2" if main else FILL, on_click=click)

        self.failed = ft.Text(size=15, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER)
        self.ask = panel(ft.Column(
            [self.failed, choice("Find best server", self.find_best, True),
             choice("Choose another", self.choose_other), choice("Try again", self.try_again)],
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=8), visible=False)
        self.main.controls.insert(self.main.controls.index(server), self.ask)

        # sign-in page in the same style
        for field in (self.in_user, self.in_pass, self.in_2fa):
            field.width, field.filled = None, True
            field.border = ft.OutlineInputBorder(
                border_radius=18, side=ft.BorderSide(0, CLEAR))
            field.fill_color, field.border_radius = FILL, 18
        self.in_btn.width, self.in_btn.height = None, 52
        self.in_btn.style = self.button.style
        self.retry_btn.width, self.retry_btn.height = None, 44
        self.retry_btn.style = ft.ButtonStyle(bgcolor=FILL, color="#FFFFFF", side=ft.BorderSide(0, CLEAR))
        self.in_err.color = "#F0718A"
        self.login.controls = [
            ft.Image(src=modern.WIND_OFF, height=120, fit=ft.BoxFit.CONTAIN),
            ft.Text("Sign in", size=28, weight=ft.FontWeight.W_600, font_family=DISPLAY_FONT,
                    text_align=ft.TextAlign.CENTER),
            ft.Text("Use your Windscribe account", size=12, color=MUTED, text_align=ft.TextAlign.CENTER),
            ft.Container(height=8), self.in_user, self.in_pass, self.in_2fa,
            self.in_btn, self.retry_btn, self.in_err]
        self.login.horizontal_alignment, self.login.spacing = ft.CrossAxisAlignment.STRETCH, 10

        # Motion: every tab slides/fades in from the direction you came from,
        # the dock selection glides, and controls answer the pointer. This is
        # pure presentation - nothing here touches the connection or its speed.
        self._current_tab = 0
        for view in self.tabs():
            view.animate_opacity = ft.Animation(240, ft.AnimationCurve.EASE_OUT)
            view.animate_offset = ft.Animation(320, ft.AnimationCurve.EASE_OUT_CUBIC)
        for item in self.items:
            item.animate = ft.Animation(260, ft.AnimationCurve.EASE_OUT)
            item.animate_scale = ft.Animation(260, ft.AnimationCurve.EASE_OUT_BACK)
            item.scale = 1
            item.on_hover = lambda e: setattr(e.control, "scale", 1.05 if e.data == "true" else 1) or e.control.update()
        self.button.animate_scale = ft.Animation(160, ft.AnimationCurve.EASE_OUT)
        self.button.on_hover = lambda e: setattr(self.button, "scale", 1.012 if e.data == "true" else 1) or self.button.update()
        self.status_pill.animate = ft.Animation(350, ft.AnimationCurve.EASE_OUT)
        self.status_dot.animate = ft.Animation(350, ft.AnimationCurve.EASE_OUT)
        server.animate_scale = ft.Animation(180, ft.AnimationCurve.EASE_OUT)
        server.on_hover = lambda e: setattr(server, "scale", 1.01 if e.data == "true" else 1) or server.update()
        self.fastest_btn.animate_scale = ft.Animation(180, ft.AnimationCurve.EASE_OUT)
        self.fastest_btn.on_hover = lambda e: setattr(self.fastest_btn, "scale", 1.01 if e.data == "true" else 1) or self.fastest_btn.update()

        self.root = page.controls[-1]
        column = self.root.content
        pill = self.dock.controls[0]
        pill.gradient, pill.border, pill.blur = (glass_gradient(),
                                                 ft.Border.all(1, "#33FFFFFF"), 18)
        pill.bgcolor, pill.border_radius = None, 28
        pill.shadow = ft.BoxShadow(blur_radius=28, color="#59000000",
                                   offset=ft.Offset(0, 10))
        self.dock.controls = [pill]
        column.spacing = 6  # same gap everywhere, incl. speed card -> dock
        column.controls.insert(0, bar)
        self.root.border_radius = 22
        self.root.clip_behavior = ft.ClipBehavior.ANTI_ALIAS
        self.root.gradient = backdrop("#2A2440")
        if self.state == "idle":
            self.info.value = "Your connection is not protected."
            self.info.visible = True
        self.refresh_button()
        page.update()

    def plan_text(self) -> str:
        s = self.sess
        if not s:
            return "—"
        if s.unlimited:
            return "Unlimited data"
        # Windscribe's traffic_used figure is the amount left on this account type
        # (see render_data); label it as such instead of an ambiguous "x of y".
        left = max(0, min(s.traffic_used, s.traffic_max))
        return f"{gigabytes(left)} left of {gigabytes(s.traffic_max)}"

    def signed_in(self, sess, creds, locations) -> None:
        CODES.update({x.name: x.country_code.lower() for x in locations})
        super().signed_in(sess, creds, locations)
        self.profile_data.value = self.plan_text()
        if self.state == "idle":
            self.info.value = "Your connection is not protected."
            self.info.visible = True
        self.refresh_button()
        self.page.update()

    def screen(self, which) -> None:
        tabs = self.tabs()
        index = tabs.index(which) if which in tabs else getattr(self, "_current_tab", 0)
        direction = 1 if index > getattr(self, "_current_tab", 0) else -1
        changed = which in tabs and index != getattr(self, "_current_tab", 0)
        super().screen(which)
        for view, item in zip(tabs, self.items):
            colour = GREEN if view is which else MUTED
            item.content.controls[0].color = item.content.controls[1].color = colour
            item.bgcolor = "#2EFFFFFF" if view is which else None
            item.scale = 1.04 if view is which else 1
        if changed and hasattr(self, "root"):
            which.opacity, which.offset = 0, ft.Offset(0.045 * direction, 0)
            self.page.update()
            self.page.run_task(self._settle_view, which)
        self._current_tab = index
        self.page.update()

    async def _settle_view(self, view) -> None:
        await asyncio.sleep(0.02)
        view.opacity, view.offset = 1, ft.Offset(0, 0)
        if view.visible:
            view.update()

    def select(self, dc) -> None:
        super().select(dc)
        if dc and hasattr(self, "bar_flag"):
            ms = self.pings.get(dc.id)
            self.bar_flag.content = modern.flag(self.country.value, 26, 18)
            self.bar_ping.value = f"{ms} ms" if ms else ""
            self.bar_ping.color = ping_colour(ms or 0)
            self.page.update()

    def set_state(self, state: str, info: str = "") -> None:
        super().set_state(state, info)
        _adapter["tunnel"] = self.state in ui.ACTIVE
        if self.state == "connecting":
            note_adapter()  # the tunnel isn't up yet, so this is the real network card
        if not hasattr(self, "root"):
            return
        on = self.state == "connected"
        self.ask.visible = False  # only shown after the chosen server fails
        if on and not self.stats.visible:
            self.stats.offset = ft.Offset(0, 1.2)
            self.page.run_task(self.slide_up)
        self.stats.visible = self.clock.visible = on
        self.bar_ping.visible = not on  # the connection card already shows the ping
        # Always show the status in words, not just via glow/colour.
        self.title.visible = True
        self.title.color = {"connected": GREEN, "connecting": "#E5B454",
                            "reconnecting": "#E5B454", "error": "#F0718A"}.get(self.state, "#FFFFFF")
        if hasattr(self, "status_dot"):
            self.status_dot.bgcolor = self.title.color
            edge = {"connected": "#664ADE9B", "connecting": "#66E5B454",
                    "reconnecting": "#66E5B454", "error": "#66F0718A"}.get(
                        self.state, "#2EFFFFFF")
            self.status_pill.border = ft.Border.all(1, edge)
        if self.state == "idle" and not info:
            self.info.value = "Your connection is not protected."
            self.info.visible = True
        self.hint.visible = False
        self.refresh_button()
        self.logo.src = self._wind_on if on else self._wind_off
        self.halo_logo.opacity = 0.9 if on else 0
        glow = {"connected": "#14432F", "error": "#3D3018", "connecting": "#3D3018"}
        self.root.gradient = backdrop(glow.get(self.state, "#2A2440"))
        self.page.update()

    def refresh_button(self) -> None:
        super().refresh_button()
        if not hasattr(self, "button"):
            return
        trying = getattr(self, "trying", False)
        if trying or self.state in ("connecting", "reconnecting"):
            self.button.content = "Cancel"
            colours = ("#E5B454", "#111014")
        elif self.state == "connected":
            self.button.content = "Disconnect"
            colours = ("#2A1E24", "#F0718A")
        else:
            self.button.content = "Connect"
            colours = ("#F2F2F2", "#111014")
        self.button.bgcolor, self.button.color = colours
        self.button.style = pill_style(*colours)

    # ---------- confirmations ----------
    def confirm(self, title: str, body: str, action_label: str, on_confirm,
                danger: bool = False) -> None:
        async def do(_e=None) -> None:
            self.page.pop_dialog()
            result = on_confirm()
            if asyncio.iscoroutine(result):
                await result

        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text(title, size=16),
            content=ft.Text(body, size=13),
            actions=[
                ft.TextButton("Cancel", on_click=lambda _e: self.page.pop_dialog()),
                ft.FilledButton(action_label, on_click=do,
                                style=ft.ButtonStyle(
                                    bgcolor="#F0718A" if danger else "#F2F2F2",
                                    color="#111014"))]))

    def confirm_reset(self, _e=None) -> None:
        self.confirm("Reset network?",
                     "This disconnects WindBro and resets its network adapter. "
                     "Use it if connections keep failing.",
                     "Reset network", self.reset_all)

    def confirm_sign_out(self, _e=None) -> None:
        self.confirm("Sign out?",
                     "This disconnects WindBro and removes the saved sign-in "
                     "from this PC.",
                     "Sign out", self.sign_out, danger=True)

    def confirm_quit(self, _e=None) -> None:
        body = ("WindBro is connected. Quitting will disconnect you."
                if self.state in ui.ACTIVE else "Quit WindBro completely?")
        self.confirm("Quit WindBro?", body, "Quit",
                     lambda: self.q.put(("quit", "")), danger=self.state in ui.ACTIVE)

    def minimise(self, _e=None) -> None:
        self.page.window.minimized = True
        self.page.update()

    def hide(self, _e=None) -> None:
        self.page.window.visible = False
        self.page.update()
        self.notify("Still running near the clock. Right-click the icon to quit.")

    async def animate(self) -> None:
        """Idle: still. Connecting: it pulses. Protected: the glow breathes."""
        up = False
        while True:
            busy = self.state in ("connecting", "reconnecting") or self.trying
            on = self.state == "connected"
            await asyncio.sleep(1.4 if on else 0.6 if busy else 1.0)
            if not (hasattr(self, "halo_logo") and self.main.visible and self.page.window.visible):
                continue
            up = not up
            self.orb.offset = ft.Offset(0, 0)
            self.orb.scale = 0.93 if up and busy else 1
            if on:
                self.halo_logo.opacity = 0.95 if up else 0.55
                self.halo_logo.update()
            self.orb.update()

    def draw_speed_graph(self) -> None:
        """Download (teal, filled) and upload (lime) lines, last ~48 seconds."""
        width, height = 320, 36
        history = self.speed_history[-48:] or [(0.0, 0.0), (0.0, 0.0)]
        peak = max(max(down, up) for down, up in history) or 1.0

        def points(index):
            step = width / max(1, len(history) - 1)
            return [(i * step, height - 3 - (height - 8) * (sample[index] / peak))
                    for i, sample in enumerate(history)]

        def line(pts, colour, stroke):
            return cv.Path([cv.Path.MoveTo(*pts[0])]
                           + [cv.Path.LineTo(*pt) for pt in pts[1:]],
                           paint=ft.Paint(color=colour, stroke_width=stroke,
                                          style=ft.PaintingStyle.STROKE,
                                          stroke_cap=ft.StrokeCap.ROUND,
                                          stroke_join=ft.StrokeJoin.ROUND))

        down_pts, up_pts = points(0), points(1)
        filled = cv.Path(
            [cv.Path.MoveTo(*down_pts[0])]
            + [cv.Path.LineTo(*pt) for pt in down_pts[1:]]
            + [cv.Path.LineTo(width, height), cv.Path.LineTo(0, height),
               cv.Path.Close()],
            paint=ft.Paint(color="#2E2DD4BF", style=ft.PaintingStyle.FILL))
        self.speed_canvas.shapes = [
            filled,
            line(down_pts, "#402DD4BF", 5), line(down_pts, TEAL, 2),
            line(up_pts, "#40B7E04A", 5), line(up_pts, LIME, 2),
        ]

    async def speed_graph_loop(self) -> None:
        while True:
            await asyncio.sleep(1)
            if self.state != "connected":
                continue
            self.speed_history.append((parse_speed(self.down.value),
                                       parse_speed(self.up.value)))
            self.speed_history = self.speed_history[-48:]
            self.draw_speed_graph()
            if self.main.visible and self.page.window.visible:
                self.speed_canvas.update()

    async def slide_up(self) -> None:
        await asyncio.sleep(0.05)
        self.stats.offset = ft.Offset(0, 0)
        self.page.update()

    def start_scan(self, _e=None) -> None:
        """Ping by itself when the app opens, and again on request."""
        if self.state in ("connecting", "reconnecting"):
            return
        _adapter["tunnel"] = self.state == "connected"
        if not _adapter["tunnel"]:
            note_adapter()
        # Freeze the visible order while pings arrive so the list doesn't jump
        # around under the user's finger; it re-sorts once the scan finishes.
        if hasattr(self, "server_list") and self.usable:
            self._scan_order = [d.id for _c, d in self.entries()]
        self.stop_scan()
        self.scanning, self.scanned, self.pings = True, 0, {}
        self.scan_task = self.page.run_task(self.scan, self.scan_id)
        self.render_ranking()

    async def connect(self, first=None, skip=None) -> None:
        """A tap tries only the chosen server. A dropped connection still looks for another by itself."""
        if skip is not None:
            return await super().connect(first, skip)
        target = first or ((self.country.value, self.selected) if self.selected else None)
        if target:
            await self.try_servers([target])

    async def try_servers(self, queue) -> None:
        self.run_id += 1
        mine, self.trying = self.run_id, True
        for n, (country, dc) in enumerate(queue, 1):
            self.progress = f"Server {n} of {len(queue)}" if len(queue) > 1 else ""
            self.country.value = country
            self.country_changed()
            self.picked = True
            self.select(dc)
            self.attempt += 1
            if self.state in ui.ACTIVE:
                await asyncio.to_thread(self.engine.stop)
                self.state = "idle"
            await ui.App.toggle(self)
            if mine != self.run_id or not self.sess:
                return  # cancelled, signed out, or a newer choice took over
            if self.state == "connected":
                self.history["worked"][str(dc.id)] = modern.time.time()
                self.save_history()
                break
            if not modern.ENGINE_EXE.is_file():
                break
        self.trying = False
        if self.state != "connected":
            if not modern.ENGINE_EXE.is_file():
                self.set_state("error", "The connection engine is missing.")
            else:
                self.set_state("error")
                self.failed.value = ("No server answered" if len(queue) > 1
                                     else f"Couldn’t connect to {queue[0][1].city}")
                self.ask.visible = True
        self.page.update()

    async def find_best(self, _e=None) -> None:
        """Every server, lowest ping first, until one really works."""
        servers = [(c, d) for c, dcs in self.usable.items() for d in dcs]
        await self.try_servers(sorted(servers, key=lambda x: self.pings.get(x[1].id) or 10 ** 9))

    async def try_again(self, _e=None) -> None:
        await self.connect()

    def choose_other(self, _e=None) -> None:
        self.ask.visible = False
        self.level, self.index = None, 0
        self.tab(1)

    async def ping_now(self, _e=None) -> None:
        """Ping to the connected server, measured the same way as the server list (as Access does)."""
        if self.state != "connected" or not self.selected:
            return
        mine = self.attempt
        self.loading[1].visible, self.ping_value.visible = True, False
        self.page.update()
        ms = await access_ping(self.selected.tunnel_hostnames)
        if mine == self.attempt and self.state == "connected":
            self.ping_value.value = f"{ms} ms" if ms else "No reply"
            self.ping_value.color = ping_colour(ms) if ms else MUTED
        self.loading[1].visible, self.ping_value.visible = False, True
        self.page.update()

    def render_data(self) -> None:
        usage, now = self.history["usage"], modern.time.time()
        days = [time.strftime("%Y-%m-%d", time.localtime(now - i * 86400)) for i in range(6, -1, -1)]
        week = [usage.get(d, 0) for d in days]
        month = sum(v for d, v in usage.items() if d.startswith(days[-1][:7]))
        blocks = [heading("Data usage")]
        s = self.sess
        if s and s.unlimited:
            blocks.append(panel(ft.Column([label("Windscribe plan"), number("Unlimited")], spacing=2)))
        elif s:
            total = max(1, s.traffic_max)
            # Windscribe's traffic_used figure is what is left on this account type.
            left = max(0, min(s.traffic_used, total))
            used = total - left
            fraction_left = left / total
            bar_colour = GREEN if fraction_left > 0.25 else "#E5B454" if fraction_left > 0.10 else "#F0718A"
            blocks.append(panel(ft.Column([
                label("Left on your Windscribe plan"),
                number(f"{gigabytes(left)}  ({fraction_left:.0%})"),
                # The bar shows what is LEFT, matching the headline above it.
                ft.ProgressBar(value=fraction_left, color=bar_colour, bgcolor="#1FFFFFFF",
                               bar_height=8, border_radius=4),
                label(f"{gigabytes(used)} used of {gigabytes(total)}")], spacing=8)))
        blocks.append(ft.Row([panel(ft.Column([label(name), number(modern.size_text(value))], spacing=2),
                                   expand=True)
                              for name, value in (("Today", week[-1]), ("This month, this PC", month))],
                             spacing=10))
        peak = max(week) or 1

        def day_label(day: str) -> str:
            parsed = time.strptime(day, "%Y-%m-%d")
            return "Today" if day == days[-1] else time.strftime("%a", parsed)

        bars = ft.Row([ft.Column([
            ft.Container(width=22, height=6 + 90 * v / peak, border_radius=6,
                         bgcolor=GREEN if d == days[-1] else "#66FFFFFF",
                         tooltip=f"{d}: {modern.size_text(v)}"),
            ft.Text(day_label(d), size=11,
                    color=GREEN if d == days[-1] else MUTED,
                    weight=ft.FontWeight.W_600 if d == days[-1] else None),
            label(d[8:])], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
            for d, v in zip(days, week)],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.END)
        blocks.append(panel(ft.Column([label("Last 7 days · " + modern.size_text(sum(week))), bars], spacing=12)))
        self.data_view.controls = blocks
        if hasattr(self, "profile_data"):
            self.profile_data.value = self.plan_text()
        self.page.update()

    def change_order(self, _e=None) -> None:
        self.order = "name" if self.order == "ping" else "ping"
        self.sort_btn.content = "A–Z" if self.order == "name" else "Ping"
        self.index = 0
        self.render_ranking()

    def ordered(self, rows) -> list:
        """Favourites first, then by the chosen order (ping or A–Z)."""
        favourites = set(self.history.get("fav", []))
        if getattr(self, "scanning", False) and getattr(self, "_scan_order", None):
            rank = {dc_id: i for i, dc_id in enumerate(self._scan_order)}
            return sorted(rows, key=lambda r: (r[1].id not in favourites,
                                               rank.get(r[1].id, len(rank))))
        if self.order == "name":
            return sorted(rows, key=lambda r: (r[1].id not in favourites,
                                               r[0].lower(), r[1].city.lower()))
        return sorted(rows, key=lambda r: (r[1].id not in favourites,
                                           self.pings.get(r[1].id) or 10 ** 9,
                                           r[0].lower(), r[1].city.lower()))

    # ---------- server list ----------
    def entries(self) -> list:
        """Flat (country, datacenter) rows, filtered by the search box."""
        text = ""
        if hasattr(self, "search") and self.search.value:
            text = self.search.value.strip().lower()
        rows = [(c, d) for c, dcs in self.usable.items() for d in dcs
                if not text or text in f"{c} {d.display_name}".lower()]
        return self.ordered(rows)

    def fastest(self):
        """(ping, country, datacenter) for the lowest measured ping, or None."""
        measured = [(self.pings[d.id], c, d) for c, dcs in self.usable.items()
                    for d in dcs if self.pings.get(d.id)]
        return min(measured, key=lambda item: item[0]) if measured else None

    def is_connected_to(self, country: str, dc) -> bool:
        return (self.state == "connected" and self.selected is not None
                and self.selected.id == dc.id and self.country.value == country)

    def render_ranking(self) -> None:
        if not hasattr(self, "server_list"):
            return
        rows = self.entries()
        total = sum(len(dcs) for dcs in self.usable.values())

        # Status line + fastest-server card (updated in place during a scan).
        if self.scanning:
            self.scan_status.value = f"Checking servers… {self.scanned} of {total}"
        elif total:
            replied = sum(1 for ms in self.pings.values() if ms)
            self.scan_status.value = (f"{replied} of {total} servers replied. "
                                      "Tap a server to connect.")
        else:
            self.scan_status.value = "No servers available for this account."
        worked = self.history.get("worked", {})
        recent = max(((worked.get(str(d.id), 0), c, d)
                      for c, dcs in self.usable.items() for d in dcs),
                     key=lambda item: item[0], default=None)
        if recent and recent[0]:
            _when, country, dc = recent
            self.recent_label.value = f"{country}, {dc.city}"
            self.recent_btn.data = (country, dc)
            self.recent_btn.visible = True
        else:
            self.recent_btn.visible = False
        best = self.fastest()
        if best:
            ms, country, dc = best
            self.fastest_label.value = (f"{country}, {dc.city} · {ms} ms"
                                        + (" · connected" if self.is_connected_to(country, dc) else ""))
        else:
            self.fastest_label.value = ("Checking servers…" if self.scanning
                                        else "Tap to check server speeds")

        # If only ping values changed, update them in place so the list
        # keeps its scroll position while a scan is running.
        signature = (self.order,
                     (self.search.value or "").strip().lower() if hasattr(self, "search") else "",
                     tuple(d.id for _c, d in rows),
                     tuple(sorted(self.history.get("fav", []))),
                     self.state,
                     self.selected.id if self.selected else None,
                     self.country.value)
        if signature == self._server_signature and self._ping_texts:
            for _country, d in rows:
                text = self._ping_texts.get(d.id)
                if text is not None:
                    ms = self.pings.get(d.id)
                    text.value = f"{ms} ms" if ms else "—"
                    text.color = ping_colour(ms) if ms else MUTED
            if self.selected:
                ms = self.pings.get(self.selected.id)
                self.bar_ping.value = f"{ms} ms" if ms else ""
                self.bar_ping.color = ping_colour(ms or 0)
            self.page.update()
            return
        self._server_signature = signature
        self._ping_texts = {}

        favourites = set(self.history.get("fav", []))
        controls = []
        if not rows:
            controls.append(panel(ft.Text(
                "No servers match your search." if total else "No servers available.",
                size=13, color=MUTED)))
        for country, d in rows:
            ms = self.pings.get(d.id)
            ping = ft.Text(f"{ms} ms" if ms else "—", size=12,
                           color=ping_colour(ms) if ms else MUTED)
            self._ping_texts[d.id] = ping
            connected = self.is_connected_to(country, d)
            subtitle = d.display_name + (" · Connected" if connected else "")
            star = ft.IconButton(
                ft.Icons.STAR if d.id in favourites else ft.Icons.STAR_BORDER,
                icon_size=18, icon_color="#E5B454" if d.id in favourites else MUTED,
                tooltip="Remove favourite" if d.id in favourites else "Favourite",
                data=d.id, on_click=self.toggle_favourite)
            controls.append(ft.Container(
                ft.Row([ft.Container(modern.flag(country, 28, 20), width=28, height=20,
                                     border_radius=4, clip_behavior=ft.ClipBehavior.ANTI_ALIAS),
                        ft.Column([ft.Text(country, size=14, weight=ft.FontWeight.W_600,
                                           max_lines=1),
                                   ft.Text(subtitle, size=11,
                                           color=GREEN if connected else MUTED, max_lines=1)],
                                  spacing=0, expand=True),
                        ping, star], spacing=10),
                padding=ft.Padding(left=14, top=8, right=6, bottom=8),
                border_radius=18, bgcolor="#14332A" if connected else FILL,
                border=ft.Border.all(1, GREEN if connected else "#1FFFFFFF"),
                ink=True, data=(country, d), on_click=self.tap_server,
                animate=ft.Animation(220, ft.AnimationCurve.EASE_OUT),
                animate_scale=ft.Animation(160, ft.AnimationCurve.EASE_OUT),
                on_hover=lambda e: setattr(e.control, "scale",
                                           1.008 if e.data == "true" else 1)
                or e.control.update()))
        self.server_list.controls = controls
        if self.selected:
            ms = self.pings.get(self.selected.id)
            self.bar_ping.value, self.bar_ping.color = (f"{ms} ms" if ms else ""), ping_colour(ms or 0)
        self.page.update()

    def toggle_favourite(self, e) -> None:
        favourites = self.history.setdefault("fav", [])
        dc_id = e.control.data
        if dc_id in favourites:
            favourites.remove(dc_id)
        else:
            favourites.append(dc_id)
        self.save_history()
        self._server_signature = None  # favourites move to the top
        self.render_ranking()

    async def connect_fastest(self, _e=None) -> None:
        best = self.fastest()
        if not best:
            if not self.scanning:
                self.start_scan()
            return
        _ms, country, dc = best
        if self.is_connected_to(country, dc):
            self.tab(0)
            return
        self.tab(0)
        await self.connect((country, dc))

    async def tap_server(self, e) -> None:
        """One tap connects (or switches) to that server."""
        country, dc = e.control.data
        self.tab(0)
        if not self.is_connected_to(country, dc):
            await self.connect((country, dc))

    # Older wheel handlers, kept as no-ops for any stale references.
    def turn(self, step: int) -> None:
        pass

    def on_scroll(self, e) -> None:
        pass

    def on_drag(self, e) -> None:
        pass

    def back(self, _e=None) -> None:
        self.render_ranking()

    async def tap_row(self, e) -> None:
        await self.tap_server(e)
