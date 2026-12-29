"""Access-style look on top of the current WindBro screens."""
import asyncio
import socket
import struct
import time
from base64 import b64decode

import flet as ft

import modern
import ui
from flags import PNG
from net_utils import resolve_one

CLEAR = ft.Colors.TRANSPARENT
SOFT = "#B9B3C9"


def backdrop(glow):
    return ft.RadialGradient(center=ft.Alignment(0, -0.55), radius=1.0,
                             colors=[glow, "#17151C", "#111014"])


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


FILL, MUTED, GREEN = "#12FFFFFF", "#9D98AC", "#4ADE9B"


def panel(content, **kw):
    return ft.Container(content, bgcolor=FILL, border_radius=18, padding=16, **kw)


def label(text):
    return ft.Text(text, size=12, color=MUTED)


def number(text):
    return ft.Text(text, size=24, weight=ft.FontWeight.BOLD)


def heading(text):
    return ft.Text(text, size=22, weight=ft.FontWeight.BOLD)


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
        self.title.size, self.title.text_align = 32, ft.TextAlign.CENTER
        info.text_align = ft.TextAlign.CENTER
        self.stats = ft.Column([card, meters], spacing=8, visible=False)

        self.button.width, self.button.height = None, 52
        self.button.style = ft.ButtonStyle(bgcolor="#F2F2F2", color="#111014")

        self.bar_flag = ft.Container(width=26, height=18, border_radius=4,
                                     clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
        self.bar_ping = ft.Text(size=12)
        self.server_name.color, self.server_name.size = "#FFFFFF", 14
        self.server_name.expand, self.server_name.max_lines = True, 1
        server = ft.Container(
            ft.Row([ft.Icon(ft.Icons.PLAY_ARROW, size=14), self.bar_flag,
                    self.server_name, self.bar_ping], spacing=10),
            padding=18, border_radius=18, bgcolor="#14FFFFFF", ink=True,
            on_click=lambda _e: self.tab(1))

        self.logo.width, self.logo.height, orb.width, orb.height = 310, 140, 360, 210
        self.halo_logo = ft.Image(src=modern.WIND_ON, width=330, height=150, fit=ft.BoxFit.CONTAIN,
                                  animate_opacity=900, opacity=0)
        frost = ft.Container(width=360, height=210, blur=16)
        centre = ft.Container(self.halo_logo, width=360, height=210, alignment=ft.Alignment.CENTER)
        stage = ft.Container(ft.Stack([centre, frost, orb], width=360, height=210),
                             alignment=ft.Alignment.CENTER)

        self.level, self.index = None, 0  # level: a country name once one is opened
        self.wheel = ft.Column(spacing=6, expand=True, alignment=ft.MainAxisAlignment.CENTER)
        self.crumb = ft.TextButton("Countries", icon=ft.Icons.CHEVRON_LEFT, on_click=self.back)
        self.order = "ping"
        self.sort_btn = ft.TextButton("Ping", icon=ft.Icons.SWAP_VERT, tooltip="Sort by ping or A–Z",
                                      on_click=self.change_order)
        self.wheel_title = heading("Servers")
        top = ft.Row([self.crumb, self.wheel_title, ft.Container(expand=True), self.sort_btn,
                      ft.IconButton(ft.Icons.REFRESH, tooltip="Ping again", icon_size=18, on_click=self.start_scan)])
        self.ranking.controls = [top, ft.GestureDetector(
            self.wheel, expand=True, on_scroll=self.on_scroll, drag_interval=60,
            on_vertical_drag_update=self.on_drag)]
        self.ranking.scroll = None

        self.main.controls = [ft.Container(expand=True), self.title, info, stage, timer_row,
                              download, ft.Container(expand=True), server, self.stats]
        orb.animate_offset = ft.Animation(220, ft.AnimationCurve.EASE_OUT)
        self.stats.animate_offset = ft.Animation(550, ft.AnimationCurve.EASE_OUT_CUBIC)
        self.main.scroll = None
        self.main.horizontal_alignment = ft.CrossAxisAlignment.STRETCH

        # one card style everywhere
        for box in (self.stats.controls[0], *self.stats.controls[1].controls, server):
            box.gradient = box.border = box.blur = None
            box.bgcolor, box.border_radius = FILL, 18
        self.title.visible = False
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

        self.profile_name.size, self.profile_plan.size, self.profile_plan.color = 17, 12, MUTED
        self.profile.controls = [
            heading("Settings"),
            panel(ft.Row([ft.Icon(ft.Icons.ACCOUNT_CIRCLE, size=44, color=GREEN),
                         ft.Column([self.profile_name, self.profile_plan], spacing=0)], spacing=12)),
            action(ft.Icons.RESTART_ALT, "Reset network", self.reset_all),
            action(ft.Icons.LOGOUT, "Sign out", self.sign_out, "#F0718A")]
        for view in (self.profile, self.data_view):
            view.horizontal_alignment, view.spacing = ft.CrossAxisAlignment.STRETCH, 10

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
            field.width, field.border, field.filled = None, ft.InputBorder.NONE, True
            field.fill_color, field.border_radius = FILL, 18
        self.in_btn.width, self.in_btn.height = None, 52
        self.in_btn.style = self.button.style
        self.retry_btn.width, self.retry_btn.height = None, 44
        self.retry_btn.style = ft.ButtonStyle(bgcolor=FILL, color="#FFFFFF", side=ft.BorderSide(0, CLEAR))
        self.in_err.color = "#F0718A"
        self.login.controls = [
            ft.Image(src=modern.WIND_OFF, height=120, fit=ft.BoxFit.CONTAIN),
            ft.Text("Sign in", size=28, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
            ft.Text("Use your Windscribe account", size=12, color=MUTED, text_align=ft.TextAlign.CENTER),
            ft.Container(height=8), self.in_user, self.in_pass, self.in_2fa,
            self.in_btn, self.retry_btn, self.in_err]
        self.login.horizontal_alignment, self.login.spacing = ft.CrossAxisAlignment.STRETCH, 10

        self.root = page.controls[-1]
        column = self.root.content
        pill = self.dock.controls[0]
        pill.gradient = pill.border = pill.blur = None
        pill.bgcolor = FILL
        self.dock.controls = [pill]
        column.controls.insert(0, bar)
        self.root.border_radius = 22
        self.root.clip_behavior = ft.ClipBehavior.ANTI_ALIAS
        self.root.gradient = backdrop("#2A2440")
        page.update()

    def signed_in(self, sess, creds, locations) -> None:
        CODES.update({x.name: x.country_code.lower() for x in locations})
        super().signed_in(sess, creds, locations)

    def screen(self, which) -> None:
        super().screen(which)
        for view, item in zip(self.tabs(), self.items):
            colour = GREEN if view is which else MUTED
            item.content.controls[0].color = item.content.controls[1].color = colour
        self.page.update()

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
        busy = self.state in ("connecting", "reconnecting") or self.trying
        self.title.visible = self.state == "reconnecting"  # keep the "Not protected" warning
        self.hint.visible = False
        self.halo_logo.opacity = 0.9 if on else 0
        glow = {"connected": "#14432F", "error": "#3D3018", "connecting": "#3D3018"}
        self.root.gradient = backdrop(glow.get(self.state, "#2A2440"))
        self.page.update()

    def minimise(self, _e=None) -> None:
        self.page.window.minimized = True
        self.page.update()

    def hide(self, _e=None) -> None:
        self.page.window.visible = False
        self.page.update()
        self.notify("Still running near the clock. Right-click the icon to quit.")

    async def animate(self) -> None:
        """Idle: WIND hops to ask for a tap. Connecting: it pulses. Protected: the glow breathes."""
        up = False
        while True:
            busy = self.state in ("connecting", "reconnecting") or self.trying
            on = self.state == "connected"
            await asyncio.sleep(1.4 if on else 0.6 if busy else 0.25)
            if not (hasattr(self, "halo_logo") and self.main.visible and self.page.window.visible):
                continue
            up = not up
            self.orb.offset = ft.Offset(0, -0.04 if up and not on and not busy else 0)
            self.orb.scale = 0.93 if up and busy else 1
            if on:
                self.halo_logo.opacity = 0.95 if up else 0.55
                self.halo_logo.update()
            self.orb.update()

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
            used = max(0, total - s.traffic_used)  # Windscribe's figure is what is left here
            blocks.append(panel(ft.Column([
                label("Left on your Windscribe plan"), number(gigabytes(max(0, total - used))),
                ft.ProgressBar(value=min(1, used / total), color=GREEN, bgcolor="#1FFFFFFF",
                               bar_height=8, border_radius=4),
                label(f"{gigabytes(used)} used of {gigabytes(total)}")], spacing=8)))
        blocks.append(ft.Row([panel(ft.Column([label(name), number(modern.size_text(value))], spacing=2),
                                   expand=True)
                              for name, value in (("Today", week[-1]), ("This month, this PC", month))],
                             spacing=10))
        peak = max(week) or 1
        bars = ft.Row([ft.Column([
            ft.Container(width=22, height=6 + 90 * v / peak, border_radius=6,
                         bgcolor=GREEN if d == days[-1] else "#33FFFFFF", tooltip=modern.size_text(v)),
            label(d[8:])], horizontal_alignment=ft.CrossAxisAlignment.CENTER)
            for d, v in zip(days, week)],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.END)
        blocks.append(panel(ft.Column([label("Last 7 days · " + modern.size_text(sum(week))), bars], spacing=12)))
        self.data_view.controls = blocks
        self.page.update()

    def change_order(self, _e=None) -> None:
        self.order = "name" if self.order == "ping" else "ping"
        self.sort_btn.content = "A–Z" if self.order == "name" else "Ping"
        self.index = 0
        self.render_ranking()

    def ordered(self, rows) -> list:
        if self.order == "name":
            return sorted(rows, key=lambda r: r[0].lower())
        return sorted(rows, key=lambda r: self.pings.get(r[2].id) or 10 ** 9)

    # ---------- server wheel ----------
    def entries(self) -> list:
        """(label, country, datacenter) rows; a country shows its fastest city."""
        found = self.servers()
        if self.level:
            return self.ordered([(d.display_name, c, d) for c, d in found if c == self.level])
        best = {}
        for c, d in found:
            if c not in best or (self.pings.get(d.id) or 1e9) < (self.pings.get(best[c].id) or 1e9):
                best[c] = d
        return self.ordered([(c, c, d) for c, d in best.items()])

    def render_ranking(self) -> None:
        if not hasattr(self, "wheel"):
            return
        rows = self.entries()
        self.index = max(0, min(self.index, len(rows) - 1))
        self.crumb.visible = bool(self.level)
        self.wheel_title.visible = not self.level
        slots = []
        for offset in range(-3, 4):
            n, far = self.index + offset, abs(offset)
            if not 0 <= n < len(rows):
                slots.append(ft.Container(height=58))
                continue
            label, country, d = rows[n]
            ms = self.pings.get(d.id)
            slots.append(ft.Container(
                ft.Row([ft.Icon(ft.Icons.PLAY_ARROW, size=14, opacity=0 if far else 1),
                        ft.Container(modern.flag(country, 28, 20), width=28, height=20, border_radius=4,
                                     clip_behavior=ft.ClipBehavior.ANTI_ALIAS),
                        ft.Text(label, size=15 if not far else 14, expand=True, max_lines=1),
                        ft.Text(f"{ms} ms" if ms else "", size=12,
                                color=ping_colour(ms or 0))], spacing=12),
                height=58, padding=ft.Padding(left=12, top=0, right=16, bottom=0), border_radius=16,
                margin=ft.Margin(left=far * far * 7, top=0, right=0, bottom=0),
                opacity=1 - far * 0.27, bgcolor="#1CFFFFFF" if not far else None,
                ink=True, data=n, on_click=self.tap_row))
        self.wheel.controls = slots
        if self.selected:
            ms = self.pings.get(self.selected.id)
            self.bar_ping.value, self.bar_ping.color = (f"{ms} ms" if ms else ""), ping_colour(ms or 0)
        self.page.update()

    def turn(self, step: int) -> None:
        self.index += step
        self.render_ranking()

    def on_scroll(self, e) -> None:
        if e.scroll_delta.y:
            self.turn(1 if e.scroll_delta.y > 0 else -1)

    def on_drag(self, e) -> None:
        if e.local_delta and abs(e.local_delta.y) > 4:
            self.turn(-1 if e.local_delta.y > 0 else 1)

    def back(self, _e=None) -> None:
        self.level, self.index = None, 0
        self.render_ranking()

    async def tap_row(self, e) -> None:
        n = e.control.data
        if n != self.index:  # first tap turns the wheel to it
            return self.turn(n - self.index)
        label, country, d = self.entries()[n]
        if not self.level:
            self.level, self.index = country, 0
            return self.render_ranking()
        self.tab(0)
        await self.connect((country, d))
