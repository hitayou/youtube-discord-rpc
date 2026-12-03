#!/usr/bin/env python3
import sys
import json
import threading
import time
import webbrowser
import queue
from pathlib import Path

try:
    import customtkinter as ctk
except ImportError:
    print("customtkinter not available. Install with: pip install customtkinter")
    sys.exit(1)

try:
    import websockets
    import asyncio
    from pypresence import Presence
except ImportError:
    pass

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False

VERSION = "1.0"
CONFIG_FILE = Path.home() / ".youtube_discord_rpc_config.json"
DEFAULT_CLIENT_ID = "1578087584733601875"
GITHUB_URL = "https://github.com/hitayou/youtube-discord-rpc"

LANG = {
    "title": "YouTube Discord RPC",
    "status_stopped": "Stopped",
    "status_running": "Running",
    "status_connecting": "Connecting...",
    "status_discord_connected": "Discord connected",
    "status_extension_connected": "Extension connected",
    "btn_start": "Start",
    "btn_stop": "Stop",
    "btn_settings": "⚙",
    "log_label": "Log",
    "settings_saved": "Settings saved",
    "discord_not_running": "Discord not running",
    "port_in_use": "Port 8765 in use",
    "started": "Started",
    "stopped": "Stopped",
    "video_playing": "Now watching",
    "video_paused": "Paused",
    "minimize_to_tray": "Minimize to tray",
    "auto_start": "Auto-start",
    "tray_show": "Show",
    "tray_hide": "Hide",
    "tray_exit": "Exit",
    "tray_running": "Running",
    "tray_stopped": "Stopped",
    "no_video": "No video detected",
    "settings_title": "Settings",
    "settings_general": "General",
    "settings_tray": "Tray",
    "settings_logs": "Logs",
    "settings_about": "About",
    "version_label": "Version",
    "github_link": "GitHub",
    "clear_logs": "Clear",
    "log_level": "Log level",
    "log_levels": ["All", "Errors & important", "Important only"],
    "save": "Save",
    "cancel": "Cancel",
    "author": "Author",
    "watch_on_youtube": "Watch on YouTube",
    "connected": "Connected",
    "disconnected": "Disconnected",
    "connecting": "Connecting...",
}

def load_config():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "client_id": DEFAULT_CLIENT_ID,
        "auto_start": False,
        "minimize_to_tray": False,
        "log_level": 0
    }

def save_config(config):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Config save error: {e}")

class LogHandler:
    def __init__(self, textbox, lang_dict, log_level=0):
        self.textbox = textbox
        self.lang = lang_dict
        self.log_level = log_level

    def log(self, message, level="INFO"):
        if self.log_level == 1 and level == "DEBUG":
            return
        if self.log_level == 2 and level not in ("ERROR", "WARNING", "IMPORTANT"):
            return
        timestamp = time.strftime("%H:%M:%S")
        self.textbox.configure(state="normal")
        self.textbox.insert("end", f"[{timestamp}] {message}\n", level.lower())
        self.textbox.see("end")
        self.textbox.configure(state="disabled")

    def set_level(self, level):
        self.log_level = level

    def clear(self):
        self.textbox.configure(state="normal")
        self.textbox.delete("1.0", "end")
        self.textbox.configure(state="disabled")

class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, parent, config, on_save_callback):
        super().__init__(parent)
        self.parent = parent
        self.config = config.copy()
        self.on_save_callback = on_save_callback

        self.title(LANG["settings_title"])
        self.geometry("460x520")
        self.minsize(440, 500)
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)

        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 460) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 520) // 2
        self.geometry(f"+{x}+{y}")

        self.setup_widgets()
        self.load_current_settings()

    def setup_widgets(self):
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=16, pady=16)

        self.tabview = ctk.CTkTabview(main, corner_radius=10)
        self.tabview.pack(fill="both", expand=True, pady=(0, 16))

        self.tab_general = self.tabview.add(LANG["settings_general"])
        self.tab_tray = self.tabview.add(LANG["settings_tray"])
        self.tab_logs = self.tabview.add(LANG["settings_logs"])
        self.tab_about = self.tabview.add(LANG["settings_about"])

        for tab in [self.tab_general, self.tab_tray, self.tab_logs, self.tab_about]:
            tab.grid_columnconfigure(0, weight=1)

        self.create_general()
        self.create_tray()
        self.create_logs()
        self.create_about()

        btns = ctk.CTkFrame(main, fg_color="transparent")
        btns.pack(fill="x")
        btns.grid_columnconfigure(0, weight=1)

        self.cancel_btn = ctk.CTkButton(btns, text=LANG["cancel"], command=self.on_cancel, width=100)
        self.cancel_btn.grid(row=0, column=1, padx=(8, 0))
        self.save_btn = ctk.CTkButton(btns, text=LANG["save"], command=self.on_save, width=100)
        self.save_btn.grid(row=0, column=2)

    def create_general(self):
        f = self.tab_general
        pad = {"padx": 16, "pady": 8}

        self.auto_var = ctk.BooleanVar(value=self.config.get("auto_start", False))
        ctk.CTkCheckBox(f, text=LANG["auto_start"], variable=self.auto_var, font=ctk.CTkFont(size=13)).grid(row=0, column=0, sticky="w", **pad)

    def create_tray(self):
        f = self.tab_tray
        pad = {"padx": 16, "pady": 8}

        self.min_var = ctk.BooleanVar(value=self.config.get("minimize_to_tray", False))
        ctk.CTkCheckBox(f, text=LANG["minimize_to_tray"], variable=self.min_var, font=ctk.CTkFont(size=13)).grid(row=0, column=0, sticky="w", **pad)
        if not HAS_TRAY:
            ctk.CTkLabel(f, text="pystray not installed", text_color="red", font=ctk.CTkFont(size=12)).grid(row=1, column=0, sticky="w", **pad)

    def create_logs(self):
        f = self.tab_logs
        pad = {"padx": 16, "pady": 8}

        ctk.CTkLabel(f, text=LANG["log_level"], font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=0, sticky="w", **pad)
        self.log_var = ctk.IntVar(value=self.config.get("log_level", 0))
        ctk.CTkOptionMenu(f, variable=self.log_var, values=["0", "1", "2"], width=80, corner_radius=8).grid(row=1, column=0, sticky="w", **pad)

        for i, txt in enumerate(LANG["log_levels"]):
            ctk.CTkButton(f, text=LANG["clear_logs"], command=self.on_clear, width=120).grid(row=5, column=0, sticky="w", **pad)

    def create_about(self):
        f = self.tab_about
        pad = {"padx": 16, "pady": 8}

        ctk.CTkLabel(f, text=LANG["title"], font=ctk.CTkFont(size=20, weight="bold")).grid(row=0, column=0, sticky="w", **pad)
        ctk.CTkLabel(f, text=f"{LANG['version_label']} 1.0 v1", font=ctk.CTkFont(size=13), text_color=("gray40", "gray60")).grid(row=1, column=0, sticky="w", **pad)

        ctk.CTkFrame(f, height=1, fg_color=("gray70", "gray30")).grid(row=2, column=0, sticky="ew", pady=(12, 8), **pad)

        ctk.CTkLabel(f, text=f"{LANG['author']} hitayou", font=ctk.CTkFont(size=13), text_color=("gray40", "gray60")).grid(row=3, column=0, sticky="w", **pad)

        link = ctk.CTkLabel(f, text=LANG["github_link"], font=ctk.CTkFont(size=12, underline=True), text_color=("blue", "lightblue"), cursor="hand2")
        link.grid(row=4, column=0, sticky="w", **pad)
        link.bind("<Button-1>", lambda e: webbrowser.open(GITHUB_URL))

        ctk.CTkFrame(f, height=1, fg_color=("gray70", "gray30")).grid(row=5, column=0, sticky="ew", pady=(16, 8), **pad)

        ctk.CTkLabel(f, text="YouTube Discord Rich Presence", font=ctk.CTkFont(size=12), text_color=("gray40", "gray60"), wraplength=400, justify="left").grid(row=6, column=0, sticky="w", **pad)
        ctk.CTkLabel(f, text="Required: Discord Desktop + Chrome/Edge with extension", font=ctk.CTkFont(size=12), text_color=("gray40", "gray60"), wraplength=400, justify="left").grid(row=7, column=0, sticky="w", **pad)

    def load_current_settings(self):
        self.auto_var.set(self.config.get("auto_start", False))
        self.min_var.set(self.config.get("minimize_to_tray", False))
        self.log_var.set(self.config.get("log_level", 0))

    def on_clear(self):
        if self.on_save_callback:
            self.on_save_callback("clear_logs")

    def on_save(self):
        self.config["auto_start"] = self.auto_var.get()
        self.config["minimize_to_tray"] = self.min_var.get()
        self.config["log_level"] = int(self.log_var.get())
        save_config(self.config)
        if self.on_save_callback:
            self.on_save_callback(self.config)
        self.destroy()

    def on_cancel(self):
        self.destroy()

class RPCManager:
    def __init__(self, log_handler, client_id, gui_callback=None, rpc_queue=None, broadcast_callback=None):
        self.log = log_handler
        self.client_id = client_id
        self.rpc = None
        self.connected = False
        self.current_video = None
        self.start_timestamp = None
        self.loop = None
        self.ws_server = None
        self.ws_clients = set()
        self.gui_callback = gui_callback
        self.rpc_queue = rpc_queue
        self.broadcast_callback = broadcast_callback
        self._shutdown = False

    def format_time(self, s):
        if not s: return "0:00"
        try:
            sec = int(s)
            return f"{sec//60}:{sec%60:02d}"
        except: return "0:00"

    def connect_discord(self):
        try:
            self.rpc = Presence(self.client_id)
            self.rpc.connect()
            self.connected = True
            self.log.log(LANG["status_discord_connected"], "IMPORTANT")
            self.broadcast({"type": "DISCORD_STATUS", "connected": True})
            return True
        except Exception as e:
            self.log.log(f"Discord error: {e}", "ERROR")
            self.connected = False
            self.broadcast({"type": "DISCORD_STATUS", "connected": False})
            return False

    def broadcast(self, msg):
        if self.broadcast_callback and self.loop:
            try:
                self.loop.call_soon_threadsafe(lambda: asyncio.run_coroutine_threadsafe(self._bcast(msg), self.loop))
            except: pass

    async def _bcast(self, msg):
        if self.ws_clients:
            data = json.dumps(msg)
            for c in self.ws_clients.copy():
                try: await c.send(data)
                except: pass

    def disconnect_discord(self):
        if self.rpc:
            try: self.rpc.clear(); self.rpc.close()
            except: pass
            self.rpc = None
        self.connected = False
        self.broadcast({"type": "DISCORD_STATUS", "connected": False})

    def update_presence(self, v):
        if not self.connected or not self.rpc or not v: return
        p = v.get("currentTime", 0) or 0
        t = v.get("duration", 0) or 0
        rem = max(0, t - p)
        paused = v.get("paused", False)

        act = {
            "details": (v.get("title") or "Unknown")[:128],
            "state": f"{v.get('author') or 'Unknown'} | aalx"[:128],
            "large_image": v.get("thumbnail", ""),
            "large_url": GITHUB_URL,
            "large_text": "YoutubeDiscordRPC",
            "small_image": "youtube_icon",
            "small_text": "YouTube",
            "buttons": [{"label": "GitHub", "url": GITHUB_URL}],
        }
        if p > 0 and t > 0:
            self.start_timestamp = int(time.time()*1000) - p*1000
            act["start"] = self.start_timestamp
            if not paused: act["end"] = self.start_timestamp + rem*1000
        if paused: act["details"] = f"⏸ {act['details']}"

        try:
            self.rpc.update(**act)
            s = LANG["video_paused"] if paused else LANG["video_playing"]
            self.log.log(f"{s} {v.get('title','Unknown')} ({self.format_time(p)}/{self.format_time(t)})", "IMPORTANT")
            if self.gui_callback: self.gui_callback(v)
        except Exception as e:
            if "rate limited" not in str(e).lower(): self.log.log(f"RPC error: {e}", "ERROR")

    def process_rpc_queue(self):
        if self.rpc_queue:
            try:
                while True:
                    self._do_update_presence(self.rpc_queue.get_nowait())
            except queue.Empty: pass

    def _do_update_presence(self, v):
        if not self.connected or not self.rpc or not v: return
        p = v.get("currentTime", 0) or 0
        t = v.get("duration", 0) or 0
        rem = max(0, t - p)
        paused = v.get("paused", False)

        act = {
            "details": (v.get("title") or "Unknown")[:128],
            "state": f"{v.get('author') or 'Unknown'} | aalx"[:128],
            "large_image": v.get("thumbnail", ""),
            "large_url": GITHUB_URL,
            "large_text": "YoutubeDiscordRPC",
            "small_image": "youtube_icon",
            "small_text": "YouTube",
            "buttons": [{"label": "GitHub", "url": GITHUB_URL}],
        }
        if p > 0 and t > 0:
            self.start_timestamp = int(time.time()*1000) - p*1000
            act["start"] = self.start_timestamp
            if not paused: act["end"] = self.start_timestamp + rem*1000
        if paused: act["details"] = f"⏸ {act['details']}"

        try:
            self.rpc.update(**act)
            s = LANG["video_paused"] if paused else LANG["video_playing"]
            self.log.log(f"{s} {v.get('title','Unknown')} ({self.format_time(p)}/{self.format_time(t)})", "IMPORTANT")
            if self.gui_callback: self.gui_callback(v)
        except Exception as e:
            if "rate limited" not in str(e).lower(): self.log.log(f"RPC error: {e}", "ERROR")

    async def ws_handler(self, ws):
        self.ws_clients.add(ws)
        self.log.log(LANG["status_extension_connected"], "IMPORTANT")
        if self.broadcast_callback and hasattr(self.broadcast_callback, '__self__'):
            app = self.broadcast_callback.__self__
            await ws.send(json.dumps({"type": "CONFIG_SYNC"}))
        try:
            async for msg in ws:
                try:
                    d = json.loads(msg)
                    if d.get("type") == "VIDEO_INFO":
                        self.current_video = d.get("data")
                        if self.rpc_queue: self.rpc_queue.put(self.current_video)
                    elif d.get("type") == "VIDEO_PROGRESS":
                        if self.current_video and self.current_video.get("videoId") == d.get("data",{}).get("videoId"):
                            self.current_video.update(d.get("data"))
                            if self.rpc_queue: self.rpc_queue.put(self.current_video)
                except Exception as e:
                    self.log.log(f"WS error: {e}", "ERROR")
        finally:
            self.ws_clients.remove(ws)
            self.log.log("Extension disconnected", "WARNING")

    async def start_ws(self):
        try:
            self.ws_server = await websockets.serve(self.ws_handler, "localhost", 8765)
            self.log.log("WS server on ws://localhost:8765", "IMPORTANT")
            await self.ws_server.wait_closed()
        except OSError as e:
            if "address already in use" in str(e).lower(): self.log.log(self.lang["port_in_use"], "ERROR")
            else: self.log.log(f"WS error: {e}", "ERROR")

    def run_ws(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try: self.loop.run_until_complete(self.start_ws())
        except Exception as e: self.log.log(f"WS error: {e}", "ERROR")

    def start(self):
        if self.connect_discord():
            threading.Thread(target=self.run_ws, daemon=True).start()
            return True
        return False

    def stop(self):
        self._shutdown = True
        self.disconnect_discord()
        if self.ws_server and self.loop:
            try: self.loop.call_soon_threadsafe(self.ws_server.close)
            except: pass
        self.log.log(LANG["stopped"], "IMPORTANT")

class YouTubeRPCApp:
    def __init__(self, root):
        self.root = root
        self.config = load_config()
        self.rpc_manager = None
        self.running = False
        self.tray_icon = None
        self.hidden = False
        self.rpc_queue = queue.Queue()

        self._setup_appearance()
        self.setup_window()
        self.create_widgets()
        self.setup_tray()
        self.root.after(1000, self.poll_rpc)

    def _setup_appearance(self):
        ctk.set_default_color_theme("blue")

    def setup_window(self):
        self.root.title(LANG["title"])
        self.root.geometry("480x480")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        try: self.root.iconbitmap(default="icon.ico")
        except: pass

    def create_tray_image(self, running=True):
        img = Image.new('RGBA', (64, 64), (0,0,0,0))
        d = ImageDraw.Draw(img)
        c = "#ff0000" if running else "#666666"
        d.polygon([(20,16),(20,48),(48,32)], fill=c)
        d.rounded_rectangle([8,8,56,56], radius=12, outline=c, width=3)
        return img

    def setup_tray(self):
        if not HAS_TRAY: return
        m = pystray.Menu(
            pystray.MenuItem(LANG["tray_show"], lambda item: self.root.after(0, self.show_win), default=True),
            pystray.MenuItem(LANG["tray_hide"], lambda item: self.root.after(0, self.hide_win)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(LANG["tray_exit"], lambda item: self.root.after(0, self.quit))
        )
        self.tray_icon = pystray.Icon("yt_rpc", self.create_tray_image(False), "YouTube Discord RPC", m)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def update_tray(self, run):
        if self.tray_icon:
            self.tray_icon.icon = self.create_tray_image(run)
            self.tray_icon.title = f"YouTube Discord RPC - {LANG['tray_running'] if run else LANG['tray_stopped']}"

    def update_tray_menu(self):
        if not HAS_TRAY or not self.tray_icon:
            return
        m = pystray.Menu(
            pystray.MenuItem(LANG["tray_show"], lambda item: self.root.after(0, self.show_win), default=True),
            pystray.MenuItem(LANG["tray_hide"], lambda item: self.root.after(0, self.hide_win)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(LANG["tray_exit"], lambda item: self.root.after(0, self.quit))
        )
        self.tray_icon.menu = m

    def show_win(self):
        self.root.deiconify()
        self.root.lift()
        self.hidden = False

    def hide_win(self):
        self.root.withdraw()
        self.hidden = True

    def quit(self):
        if self.running: self.stop_rpc()
        if self.tray_icon:
            self.tray_icon.stop()
            self.tray_icon = None
        self.root.destroy()

    def create_widgets(self):
        self.main_frame = ctk.CTkScrollableFrame(self.root, fg_color="transparent", corner_radius=0)
        self.main_frame.pack(fill="both", expand=True, padx=16, pady=16)

        self._create_header()
        self._create_log_card()
        self._create_control_row()
        self.sync_state()

    def rebuild_ui(self):
        if hasattr(self, "main_frame") and self.main_frame:
            self.main_frame.destroy()
        self.create_widgets()
        if self.rpc_manager:
            self.rpc_manager.log = self.log_handler

    def sync_state(self):
        if hasattr(self, "status_var"):
            self.status_var.set(LANG["status_stopped"] if not self.running else LANG["status_running"])
        if hasattr(self, "start_btn"):
            self.start_btn.configure(text=LANG["btn_stop"] if self.running else LANG["btn_start"])
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text_color=("red", "#ff6b6b") if not self.running else ("green", "#69db7c"))
        if hasattr(self, "vtitle"):
            self.vtitle.set(LANG["no_video"])

    def _create_header(self):
        hdr = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 16))
        hdr.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(hdr, text=LANG["title"], font=ctk.CTkFont(size=20, weight="bold"))
        self.title_label.grid(row=0, column=0, sticky="w")

        self.settings_btn = ctk.CTkButton(hdr, text=LANG["btn_settings"], width=36, height=36, corner_radius=10, font=ctk.CTkFont(size=16), command=self.open_settings)
        self.settings_btn.grid(row=0, column=1, sticky="e")

    def _create_log_card(self):
        card = ctk.CTkFrame(self.main_frame, corner_radius=12)
        card.pack(fill="both", expand=True)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=16, pady=16)
        inner.grid_columnconfigure(0, weight=1)
        inner.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(inner, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        header.grid_columnconfigure(0, weight=1)

        self.log_label = ctk.CTkLabel(header, text=LANG["log_label"], font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
        self.log_label.grid(row=0, column=0, sticky="w")

        self.log_textbox = ctk.CTkTextbox(inner, height=200, corner_radius=8, font=ctk.CTkFont(family="Consolas", size=12), state="disabled", wrap="word")
        self.log_textbox.grid(row=1, column=0, sticky="nsew")
        self.log_textbox.tag_config("info", foreground="gray50")
        self.log_textbox.tag_config("error", foreground="#ff6b6b")
        self.log_textbox.tag_config("warning", foreground="#ffd93d")
        self.log_textbox.tag_config("important", foreground="#74c0fc")
        self.log_textbox.tag_config("success", foreground="#69db7c")

        self.log_handler = LogHandler(self.log_textbox, LANG, self.config.get("log_level", 0))

    def _create_control_row(self):
        cf = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        cf.pack(fill="x", pady=(16, 0))
        cf.grid_columnconfigure(1, weight=1)

        self.start_btn = ctk.CTkButton(cf, text=LANG["btn_start"], height=44, corner_radius=10, font=ctk.CTkFont(size=14, weight="bold"), command=self.toggle)
        self.start_btn.grid(row=0, column=0, sticky="w")

        self.status_var = ctk.StringVar(value=LANG["status_stopped"])
        self.status_lbl = ctk.CTkLabel(cf, textvariable=self.status_var, font=ctk.CTkFont(size=13, weight="bold"), text_color=("red", "#ff6b6b"))
        self.status_lbl.grid(row=0, column=1, sticky="w", padx=20)

    def broadcast(self, msg):
        if self.rpc_manager: self.rpc_manager.broadcast(msg)

    def _sync_config_to_extension(self):
        self.broadcast({"type": "CONFIG_SYNC"})

    def open_settings(self):
        def cb(res):
            if res == "clear_logs":
                self.log_handler.clear()
                return
            if isinstance(res, dict):
                self.config = res
                save_config(self.config)
                self.rebuild_ui()
                self.root.title(LANG["title"])
                self.log_handler.log(LANG["settings_saved"], "IMPORTANT")
                self._sync_config_to_extension()
                self.update_tray_menu()
                self.log_handler.set_level(self.config.get("log_level", 0))
        SettingsDialog(self.root, self.config, cb)

    def on_video(self, v):
        t = v.get("title", "Unknown")
        a = v.get("author", "Unknown")
        p = v.get("currentTime", 0) or 0
        d = v.get("duration", 0) or 0
        pa = v.get("paused", False)
        s = LANG["video_paused"] if pa else LANG["video_playing"]
        self.log_handler.log(f"{s} {t} ({self.fmt(p)}/{self.fmt(d)}) by {a}", "INFO")

    def fmt(self, s):
        if not s: return "0:00"
        try: sec = int(s); return f"{sec//60}:{sec%60:02d}"
        except: return "0:00"

    def poll_rpc(self):
        if self.rpc_manager: self.rpc_manager.process_rpc_queue()
        self.root.after(1000, self.poll_rpc)

    def toggle(self):
        if self.running: self.stop_rpc()
        else: self.start_rpc()

    def start_rpc(self):
        self.running = True
        self.start_btn.configure(text=LANG["btn_stop"])
        self.status_var.set(LANG["status_connecting"])
        self.status_lbl.configure(text_color=("orange", "#ffd93d"))
        self.log_handler.log(LANG["started"], "IMPORTANT")
        self.update_tray(True)
        self.rpc_manager = RPCManager(self.log_handler, DEFAULT_CLIENT_ID, gui_callback=self.on_video, rpc_queue=self.rpc_queue, broadcast_callback=self.broadcast)
        threading.Thread(target=self.run_rpc, daemon=True).start()
        self.broadcast({"type": "CONFIG_SYNC"})

    def run_rpc(self):
        ok = self.rpc_manager.start()
        if ok:
            self.root.after(0, lambda: (self.status_var.set(LANG["status_running"]), self.status_lbl.configure(text_color=("green", "#69db7c"))))
        else: self.root.after(0, self.stop_rpc)

    def stop_rpc(self):
        if self.rpc_manager: self.rpc_manager.stop()
        self.running = False
        self.root.after(0, self._ui_stopped)

    def _ui_stopped(self):
        self.start_btn.configure(text=LANG["btn_start"])
        self.status_var.set(LANG["status_stopped"])
        self.status_lbl.configure(text_color=("red", "#ff6b6b"))
        self.update_tray(False)

    def on_close(self):
        if self.config.get("minimize_to_tray", False) and HAS_TRAY: self.hide_win()
        else: self.quit()

def main():
    ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    try: root.tk.call('tk', 'scaling', 1.25)
    except: pass
    YouTubeRPCApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()