#!/usr/bin/env python3
"""
YouTube Discord RPC - Modern Web GUI (pywebview + Tailwind CSS)
"""

import sys
import json
import threading
import time
import webbrowser
import queue
import os
import base64
import winreg
import asyncio
import weakref
import websockets
from pathlib import Path
from pypresence import Presence

os.environ.setdefault('WEBVIEW2_DISABLE_ACCESSIBILITY', '1')
os.environ.setdefault('WEBVIEW2_ADDITIONAL_BROWSER_ARGS', '--disable-renderer-accessibility --disable-features=Accessibility')
os.environ.setdefault('WEBVIEW_BACKEND', 'edgechromium')

try:
    import webview
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False

VERSION = "1.0 v2"
CONFIG_FILE = Path.home() / ".youtube_discord_rpc_config.json"
DEFAULT_CLIENT_ID = "1578087584733601875"
GITHUB_URL = "https://github.com/hitayou/youtube-discord-rpc"
AUTO_START_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTO_START_REG_NAME = "YouTubeDiscordRPC"

LANG = {
    "status_discord_connected": "Discord подключён",
    "status_extension_connected": "Расширение подключено",
    "port_in_use": "Порт 8765 занят",
    "started": "Запущено",
    "stopped": "Остановлено",
    "video_playing": "Смотрит",
    "video_paused": "На паузе",
    "tray_show": "Показать",
    "tray_hide": "Скрыть",
    "tray_exit": "Выход",
    "tray_running": "Запущено",
    "tray_stopped": "Остановлено",
}


def get_resource_path(relative_path):
    base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def get_app_icon_base64():
    for name in ("icon.png", "icon.ico"):
        path = get_resource_path(name)
        if os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    ext = "png" if name.endswith(".png") else "x-icon"
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                    return f"data:image/{ext};base64,{b64}"
            except Exception:
                pass
    return ""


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


def get_executable_path():
    if getattr(sys, 'frozen', False):
        return sys.executable
    return os.path.abspath(sys.argv[0])


def set_autostart(enable: bool):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTO_START_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enable:
                exe_path = get_executable_path()
                winreg.SetValueEx(key, AUTO_START_REG_NAME, 0, winreg.REG_SZ, f'"{exe_path}"')
            else:
                try:
                    winreg.DeleteValue(key, AUTO_START_REG_NAME)
                except FileNotFoundError:
                    pass
    except Exception as e:
        print(f"Autostart registry error: {e}")


# ============================================================================
# HTML FRONTEND
# ============================================================================

HTML_UI = r"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>YouTube Discord RPC</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://unpkg.com/lucide@latest"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg: #0d0f13;
            --bg-elevated: #14171c;
            --card: #181c22;
            --border: rgba(255, 255, 255, 0.08);
            --border-hover: rgba(255, 255, 255, 0.15);
            --fg: #f1f3f5;
            --fg-muted: #8b919a;
            --fg-subtle: #5c626d;
            --accent: #ff0033;
            --accent-dim: #cc0029;
            --accent-glow: rgba(255, 0, 51, 0.35);
            --discord: #5865f2;
            --green: #10b981;
            --amber: #f59e0b;
            --red: #ef4444;
            --blue: #3b82f6;
        }

        * {
            box-sizing: border-box;
            scrollbar-width: thin;
            scrollbar-color: #2a2f3a var(--bg);
            user-select: none;
            -webkit-user-select: none;
        }

        body {
            background: var(--bg);
            color: var(--fg);
            font-family: 'Inter', sans-serif;
            overflow: hidden;
            margin: 0;
        }

        .custom-scrollbar::-webkit-scrollbar { width: 5px; }
        .custom-scrollbar::-webkit-scrollbar-track { background: transparent; }
        .custom-scrollbar::-webkit-scrollbar-thumb {
            background: #2a2f3a;
            border-radius: 3px;
        }

        .surface {
            background: var(--card);
            border: 1px solid var(--border);
        }

        .accent-gradient {
            background: linear-gradient(135deg, var(--accent) 0%, var(--accent-dim) 100%);
        }
        .accent-gradient-hover:hover {
            background: linear-gradient(135deg, #ff1a47 0%, #e6002b 100%);
            box-shadow: 0 0 20px var(--accent-glow);
        }

        .discord-gradient {
            background: linear-gradient(135deg, var(--discord) 0%, #4752c4 100%);
        }
        .discord-gradient-hover:hover {
            background: linear-gradient(135deg, #6a74f5 0%, #5865f2 100%);
            box-shadow: 0 0 20px rgba(88, 101, 242, 0.35);
        }

        .status-dot {
            display: inline-block;
            width: 8px;
            height: 8px;
            border-radius: 50%;
            flex-shrink: 0;
        }
        .status-dot.online { background: var(--green); box-shadow: 0 0 8px var(--green); }
        .status-dot.offline { background: var(--red); box-shadow: 0 0 8px var(--red); }
        .status-dot.waiting { background: var(--amber); box-shadow: 0 0 8px var(--amber); }

        .modal-backdrop {
            background: rgba(13, 15, 19, 0.88);
            backdrop-filter: blur(10px);
        }

        .toggle-track {
            display: inline-block;
            width: 42px;
            height: 24px;
            border-radius: 9999px;
            background: #2a2f3a;
            transition: background 0.2s ease;
            position: relative;
            flex-shrink: 0;
        }
        .toggle-track::after {
            content: '';
            position: absolute;
            top: 3px;
            left: 3px;
            width: 18px;
            height: 18px;
            border-radius: 50%;
            background: #ffffff;
            box-shadow: 0 2px 4px rgba(0,0,0,0.4);
            transition: transform 0.2s cubic-bezier(0.34, 1.56, 0.64, 1);
        }
        input.toggle-input:checked + .toggle-track {
            background: var(--accent);
        }
        input.toggle-input:checked + .toggle-track::after {
            transform: translateX(18px);
        }

        .progress-track {
            background: rgba(255, 255, 255, 0.08);
        }
        .progress-fill {
            height: 100%;
            border-radius: 9999px;
            background: linear-gradient(135deg, var(--accent) 0%, var(--accent-dim) 100%);
            transition: width 0.25s linear;
            width: 0%;
        }
        .progress-fill.paused {
            background: linear-gradient(135deg, var(--amber) 0%, #d97706 100%);
        }

        .btn-ghost {
            background: transparent;
            border: 1px solid transparent;
            transition: all 0.15s ease;
        }
        .btn-ghost:hover {
            background: rgba(255,255,255,0.06);
            border-color: var(--border-hover);
        }

        .input-field {
            background: var(--bg);
            border: 1px solid var(--border);
            color: var(--fg);
        }
        .input-field:focus {
            outline: none;
            border-color: var(--accent);
        }

        .tab-btn {
            position: relative;
            color: var(--fg-muted);
            transition: color 0.15s ease;
        }
        .tab-btn::after {
            content: '';
            position: absolute;
            bottom: -1px;
            left: 0;
            right: 0;
            height: 2px;
            background: var(--accent);
            transform: scaleX(0);
            transition: transform 0.2s ease;
        }
        .tab-btn.active, .tab-btn:hover { color: var(--fg); }
        .tab-btn.active::after { transform: scaleX(1); }
    </style>
</head>
<body class="h-screen w-screen flex flex-col">
    <!-- Header -->
    <header class="h-12 px-4 flex items-center justify-between border-b border-white/5 bg-[var(--bg)] shrink-0">
        <div class="flex items-center gap-2">
            <span class="text-sm font-semibold text-white tracking-tight">YT Discord RPC</span>
            <span class="text-[10px] font-mono text-[var(--fg-subtle)] px-1.5 py-0.5 rounded bg-white/5">1.0 v2</span>
        </div>
        <button id="settings-btn" class="btn-ghost w-8 h-8 rounded-lg text-[var(--fg-muted)] hover:text-white flex items-center justify-center" title="Настройки">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/>
                <circle cx="12" cy="12" r="3"/>
            </svg>
        </button>
    </header>

    <!-- Main Content -->
    <main class="flex-1 overflow-y-auto overflow-x-hidden custom-scrollbar p-3 md:p-4 space-y-3">
        
        <!-- Now Playing Card -->
        <section class="surface rounded-2xl p-4 md:p-5 relative overflow-hidden">
            <div class="relative flex flex-col md:flex-row gap-4 items-start md:items-center">
                <!-- Video Thumbnail -->
                <div class="w-full md:w-40 flex-shrink-0 relative" style="aspect-ratio: 16/9;">
                    <img id="video-thumb" alt="Video thumbnail" class="w-full h-full rounded-xl object-cover hidden">
                    <div id="thumb-placeholder" class="w-full h-full rounded-xl flex items-center justify-center flex-col gap-2 bg-[var(--bg)] border border-[var(--border)]">
                        <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="text-[var(--fg-subtle)]">
                            <polygon points="23 7 16 12 23 17 23 7"></polygon>
                            <rect x="1" y="5" width="15" height="14" rx="2" ry="2"></rect>
                        </svg>
                        <span class="text-xs font-medium text-[var(--fg-muted)]">Нет видео</span>
                    </div>
                </div>

                <!-- Video Info -->
                <div class="flex-1 min-w-0 md:text-left">
                    <h2 id="video-title" class="font-semibold text-base md:text-lg leading-snug truncate text-white">—</h2>
                    <p id="video-author" class="text-xs text-[var(--fg-muted)] mt-1 truncate">—</p>
                    
                    <!-- Progress Section -->
                    <div class="mt-3 space-y-2">
                        <div class="flex justify-between text-[11px] font-mono text-[var(--fg-subtle)]">
                            <span id="current-time">0:00</span>
                            <span id="time-left" class="text-[var(--amber)]">-0:00</span>
                        </div>
                        <div class="w-full h-1.5 progress-track rounded-full overflow-hidden">
                            <div id="progress-fill" class="progress-fill"></div>
                        </div>
                    </div>

                    <!-- Status Badge -->
                    <div class="mt-3 inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-[var(--bg)] border border-[var(--border)]">
                        <span id="play-status-dot" class="status-dot offline"></span>
                        <span id="play-status-text" class="text-[11px] font-medium text-[var(--fg-muted)]">Ожидание видео</span>
                    </div>
                </div>
            </div>
        </section>

        <!-- Status Row -->
        <section class="grid grid-cols-2 gap-3">
            <div class="surface rounded-xl px-3 py-2.5 flex items-center justify-between">
                <div class="flex items-center gap-2">
                    <span id="discord-status-dot" class="status-dot offline"></span>
                    <span class="text-xs font-medium text-[var(--fg-muted)]">Discord</span>
                </div>
                <span id="discord-status-text" class="text-xs font-semibold text-[var(--fg-subtle)]">Отключено</span>
            </div>
            <div class="surface rounded-xl px-3 py-2.5 flex items-center justify-between">
                <div class="flex items-center gap-2">
                    <span id="extension-status-dot" class="status-dot offline"></span>
                    <span class="text-xs font-medium text-[var(--fg-muted)]">Расширение</span>
                </div>
                <span id="extension-status-text" class="text-xs font-semibold text-[var(--fg-subtle)]">Отключено</span>
            </div>
        </section>

        <!-- Logs -->
        <section class="surface rounded-2xl overflow-hidden flex flex-col">
            <div class="px-4 py-3 border-b border-[var(--border)] flex items-center justify-between bg-[var(--bg)]/50">
                <div class="flex items-center gap-2">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-[var(--fg-subtle)]">
                        <path d="M4 17l.858-5.131 1.371-2.167a1 1 0 0 1 1.732-.916h4.08a1 1 0 0 1 1.732.917l1.371 2.167L20 17"></path>
                        <path d="M12 11v6"></path>
                        <path d="M12 7v4"></path>
                    </svg>
                    <span class="text-[11px] font-semibold text-[var(--fg-muted)] uppercase tracking-wider">Логи</span>
                </div>
                <button id="clear-logs-btn" class="btn-ghost px-2.5 py-1.5 rounded-lg text-[11px] text-[var(--fg-muted)] hover:text-[var(--red)] flex items-center gap-1.5" title="Очистить логи">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <polyline points="3 6 5 6 21 6"></polyline>
                        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                        <line x1="10" y1="11" x2="10" y2="17"></line>
                        <line x1="14" y1="11" x2="14" y2="17"></line>
                    </svg>
                    <span>Очистить</span>
                </button>
            </div>
            <div id="logs-container" class="p-3 font-mono text-[11px] leading-relaxed space-y-1 max-h-40 overflow-y-auto custom-scrollbar">
                <div class="text-[var(--fg-subtle)] italic">Готов к работе</div>
            </div>
        </section>
    </main>

    <!-- Bottom Control Bar -->
    <footer class="border-t border-white/5 bg-[var(--bg)] shrink-0 p-3 md:p-4">
        <button id="toggle-rpc-btn" class="w-full py-3.5 rounded-xl accent-gradient text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-[0_0_20px_var(--accent-glow)] accent-gradient-hover transition-all duration-200" title="Запустить/Остановить RPC">
            <svg id="toggle-icon" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="5 3 19 12 5 21 5 3"></polygon>
            </svg>
            <span id="toggle-text">Запустить</span>
        </button>
    </footer>

    <!-- ================= SETTINGS MODAL ================= -->
    <div id="settings-modal" class="fixed inset-0 z-50 hidden modal-backdrop flex items-center justify-center p-4">
        <div class="surface rounded-2xl w-full max-w-md shadow-2xl overflow-hidden flex flex-col" style="max-height: 90vh;">
            <div class="px-5 py-3.5 border-b border-[var(--border)] flex items-center justify-between bg-[var(--bg)]/50">
                <h2 class="text-sm font-semibold text-white">Настройки</h2>
                <button id="close-settings" class="btn-ghost w-8 h-8 rounded-lg text-[var(--fg-muted)] hover:text-white flex items-center justify-center">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <line x1="18" y1="6" x2="6" y2="18"></line>
                        <line x1="6" y1="6" x2="18" y2="18"></line>
                    </svg>
                </button>
            </div>
            <div class="flex border-b border-[var(--border)] overflow-x-auto">
                <button class="tab-btn active whitespace-nowrap px-4 py-2.5 text-sm font-medium" data-tab="general">Основные</button>
                <button class="tab-btn whitespace-nowrap px-4 py-2.5 text-sm font-medium" data-tab="tray">Трей</button>
                <button class="tab-btn whitespace-nowrap px-4 py-2.5 text-sm font-medium" data-tab="logs">Логи</button>
                <button class="tab-btn whitespace-nowrap px-4 py-2.5 text-sm font-medium" data-tab="about">О программе</button>
            </div>
            <div class="p-5 flex-1 overflow-y-auto custom-scrollbar">
                <!-- General Tab -->
                <div class="tab-content space-y-3" id="tab-general">
                    <div class="surface rounded-xl p-3">
                        <div class="flex items-center justify-between">
                            <span class="text-sm font-medium text-[var(--fg)]">Автозапуск с Windows</span>
                            <label class="cursor-pointer">
                                <input type="checkbox" id="toggle-autostart" class="toggle-input sr-only">
                                <span class="toggle-track"></span>
                            </label>
                        </div>
                    </div>
                </div>
                <!-- Tray Tab -->
                <div class="tab-content hidden space-y-3" id="tab-tray">
                    <p class="text-xs text-[var(--fg-subtle)] mb-3">Действие при нажатии на крестик (закрытие окна):</p>
                    <div class="surface rounded-xl p-3">
                        <div class="space-y-2">
                            <label class="flex items-center gap-3 p-2 rounded-lg hover:bg-[var(--bg)] cursor-pointer transition-colors">
                                <input type="radio" name="tray-behavior" value="hide" class="accent-[var(--accent)]">
                                <span class="text-sm text-[var(--fg)]">Сворачивать в трей</span>
                            </label>
                            <label class="flex items-center gap-3 p-2 rounded-lg hover:bg-[var(--bg)] cursor-pointer transition-colors">
                                <input type="radio" name="tray-behavior" value="exit" class="accent-[var(--accent)]">
                                <span class="text-sm text-[var(--fg)]">Полностью выходить</span>
                            </label>
                        </div>
                    </div>
                </div>

                <!-- Logs Tab -->
                <div class="tab-content hidden space-y-3" id="tab-logs">
                    <div class="surface rounded-xl p-3">
                        <label class="block text-xs font-medium text-[var(--fg-muted)] mb-2">Уровень детализации логов</label>
                        <select id="log-level-select" class="input-field w-full px-3 py-2 rounded-lg text-sm">
                            <option value="0">Все</option>
                            <option value="1">Ошибки и важное</option>
                            <option value="2">Только важное</option>
                        </select>
                    </div>
                    <div>
                        <button id="clear-logs-modal-btn" class="w-full py-2.5 rounded-lg border border-[var(--border)] text-sm text-[var(--fg-muted)] hover:text-[var(--red)] hover:bg-[var(--red)]/5 hover:border-[var(--red)]/20 transition-all flex items-center justify-center gap-2">
                            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <polyline points="3 6 5 6 21 6"></polyline>
                                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                                <line x1="10" y1="11" x2="10" y2="17"></line>
                                <line x1="14" y1="11" x2="14" y2="17"></line>
                            </svg>
                            Очистить историю логов
                        </button>
                    </div>
                </div>

                <!-- About Tab -->
                <div class="tab-content hidden space-y-5" id="tab-about">
                    <div class="text-center">
                        <div id="about-icon-fallback" class="w-14 h-14 rounded-xl accent-gradient flex items-center justify-center mx-auto mb-3 shadow-[0_0_20px_var(--accent-glow)]">
                            <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <polygon points="5 3 19 12 5 21 5 3"></polygon>
                            </svg>
                        </div>
                        <img id="about-exe-icon" src="" alt="App icon" class="w-14 h-14 rounded-xl mx-auto mb-3 shadow-[0_0_20px_var(--accent-glow)] hidden">
                        <h3 class="text-base font-bold text-white">YouTube Discord RPC</h3>
                        <p class="text-xs text-[var(--fg-muted)]">1.0 v2</p>
                    </div>
                    <div class="space-y-2 text-sm text-[var(--fg-muted)]">
                        <p>Показывает информацию о YouTube видео в статусе Discord Rich Presence.</p>
                        <p class="text-xs text-[var(--fg-subtle)]">Требуется: Discord Desktop + расширение для браузера.</p>
                    </div>
                    <div class="pt-3 border-t border-[var(--border)]">
                        <a href="#" id="github-link" class="flex items-center gap-2 text-sm text-[var(--accent)] hover:text-[var(--accent-dim)] transition-colors underline-offset-4">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"></path>
                            </svg>
                            GitHub репозиторий
                        </a>
                    </div>
                </div>

            </div>

            <div class="px-5 py-3.5 border-t border-[var(--border)] bg-[var(--bg)]/50 flex justify-end gap-2">
                <button id="settings-cancel" class="btn-ghost px-4 py-2 rounded-lg text-sm text-[var(--fg-muted)]">Отмена</button>
                <button id="settings-save" class="px-5 py-2 rounded-lg text-sm font-semibold text-white accent-gradient accent-gradient-hover transition-all shadow-[0_0_16px_var(--accent-glow)]">Сохранить</button>
            </div>
        </div>
    </div>
    <script>
        // Безопасный вызов Python API
        function getApi() {
            return (window.pywebview && window.pywebview.api) ? window.pywebview.api : null;
        }

        const ICON_PLAY = '<polygon points="5 3 19 12 5 21 5 3"></polygon>';
        const ICON_STOP = '<circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" fill="none"></circle><circle cx="12" cy="12" r="4" fill="currentColor"></circle>';

        let state = {
            running: false,
            discordConnected: false,
            extensionConnected: false,
            currentVideo: null,
            config: {},
            logLevel: 0
        };

        const els = {
            toggleBtn: document.getElementById('toggle-rpc-btn'),
            toggleIcon: document.getElementById('toggle-icon'),
            toggleText: document.getElementById('toggle-text'),
            videoThumb: document.getElementById('video-thumb'),
            thumbPlaceholder: document.getElementById('thumb-placeholder'),
            videoTitle: document.getElementById('video-title'),
            videoAuthor: document.getElementById('video-author'),
            currentTime: document.getElementById('current-time'),
            timeLeft: document.getElementById('time-left'),
            progressFill: document.getElementById('progress-fill'),
            playStatusDot: document.getElementById('play-status-dot'),
            playStatusText: document.getElementById('play-status-text'),
            discordStatusDot: document.getElementById('discord-status-dot'),
            discordStatusText: document.getElementById('discord-status-text'),
            extensionStatusDot: document.getElementById('extension-status-dot'),
            extensionStatusText: document.getElementById('extension-status-text'),
            logsContainer: document.getElementById('logs-container'),
            clearLogsBtn: document.getElementById('clear-logs-btn'),
            settingsBtn: document.getElementById('settings-btn'),
            settingsModal: document.getElementById('settings-modal'),
            closeSettings: document.getElementById('close-settings'),
            settingsCancel: document.getElementById('settings-cancel'),
            settingsSave: document.getElementById('settings-save'),
            toggleAutostart: document.getElementById('toggle-autostart'),
            trayRadios: document.querySelectorAll('input[name="tray-behavior"]'),
            logLevelSelect: document.getElementById('log-level-select'),
            clearLogsModalBtn: document.getElementById('clear-logs-modal-btn'),
            githubLink: document.getElementById('github-link'),
            aboutIconFallback: document.getElementById('about-icon-fallback'),
            aboutExeIcon: document.getElementById('about-exe-icon'),
            tabBtns: document.querySelectorAll('.tab-btn'),
            tabContents: document.querySelectorAll('.tab-content'),
        };

        els.videoThumb.addEventListener('load', () => {
            if (els.videoThumb.getAttribute('src')) {
                els.videoThumb.classList.remove('hidden');
                els.thumbPlaceholder.classList.add('hidden');
            }
        });
        els.videoThumb.addEventListener('error', () => {
            els.videoThumb.classList.add('hidden');
            els.thumbPlaceholder.classList.remove('hidden');
        });

        function applyConfigToUI(config) {
            state.config = config;
            state.logLevel = config.log_level || 0;
            els.logLevelSelect.value = state.logLevel;
            els.toggleAutostart.checked = Boolean(config.auto_start);
            const trayVal = config.minimize_to_tray ? 'hide' : 'exit';
            els.trayRadios.forEach(r => { r.checked = (r.value === trayVal); });
        }

        document.addEventListener('DOMContentLoaded', () => {
            els.toggleBtn.addEventListener('click', () => {
                const api = getApi();
                if (api) api.toggle_rpc();
            });

            els.clearLogsBtn.addEventListener('click', () => {
                const api = getApi();
                if (api) api.clear_logs();
                els.logsContainer.innerHTML = '<div class="text-[var(--fg-subtle)] italic">Логи очищены</div>';
            });

            els.settingsBtn.addEventListener('click', () => {
                applyConfigToUI(state.config);
                els.settingsModal.classList.remove('hidden');
            });

            const closeModal = () => {
                els.settingsModal.classList.add('hidden');
            };
            els.closeSettings.addEventListener('click', closeModal);
            els.settingsCancel.addEventListener('click', closeModal);

            els.settingsSave.addEventListener('click', async () => {
                let minimizeToTray = false;
                els.trayRadios.forEach(r => {
                    if (r.checked && r.value === 'hide') minimizeToTray = true;
                });
                const config = {
                    auto_start: els.toggleAutostart.checked,
                    minimize_to_tray: minimizeToTray,
                    log_level: parseInt(els.logLevelSelect.value) || 0,
                    client_id: state.config.client_id || '1578087584733601875'
                };
                const api = getApi();
                if (api) await api.save_settings(config);
                applyConfigToUI(config);
                closeModal();
                addLog('Настройки сохранены', 'IMPORTANT');
            });

            els.clearLogsModalBtn.addEventListener('click', () => {
                const api = getApi();
                if (api) api.clear_logs();
                els.logsContainer.innerHTML = '<div class="text-[var(--fg-subtle)] italic">Логи очищены</div>';
                closeModal();
            });

            els.githubLink.addEventListener('click', (e) => {
                e.preventDefault();
                const api = getApi();
                if (api) api.open_github();
            });

            els.tabBtns.forEach(btn => {
                btn.addEventListener('click', () => {
                    els.tabBtns.forEach(b => b.classList.remove('active'));
                    btn.classList.add('active');
                    els.tabContents.forEach(tc => tc.classList.add('hidden'));
                    document.getElementById('tab-' + btn.dataset.tab).classList.remove('hidden');
                });
            });
        });

        window.addEventListener('pywebviewready', async () => {
            const api = getApi();
            if (!api) return;
            try {
                const config = await api.get_config();
                applyConfigToUI(config);
                const iconData = await api.get_app_icon();
                if (iconData) {
                    els.aboutExeIcon.src = iconData;
                    els.aboutExeIcon.classList.remove('hidden');
                    els.aboutIconFallback.classList.add('hidden');
                }
            } catch (e) {
                console.error('Init error:', e);
            }
        });

        window.updateRpcState = function(running, dc, ec) {
            state.running = running;
            state.discordConnected = dc;
            state.extensionConnected = ec;
            if (running) {
                els.toggleBtn.classList.remove('accent-gradient', 'accent-gradient-hover');
                els.toggleBtn.classList.add('discord-gradient', 'discord-gradient-hover');
                els.toggleText.textContent = 'Остановить';
                els.toggleIcon.innerHTML = ICON_STOP;
            } else {
                els.toggleBtn.classList.remove('discord-gradient', 'discord-gradient-hover');
                els.toggleBtn.classList.add('accent-gradient', 'accent-gradient-hover');
                els.toggleText.textContent = 'Запустить';
                els.toggleIcon.innerHTML = ICON_PLAY;
                window.updateVideoInfo(null);
            }
            updateStatusBadge(els.discordStatusDot, els.discordStatusText, dc, running);
            updateStatusBadge(els.extensionStatusDot, els.extensionStatusText, ec, running);
        };

        function updateStatusBadge(dotEl, textEl, connected, running) {
            if (connected) {
                dotEl.className = 'status-dot online';
                textEl.textContent = 'Подключено';
                textEl.className = 'text-xs font-semibold text-[var(--green)]';
            } else if (running) {
                dotEl.className = 'status-dot waiting';
                textEl.textContent = 'Ожидание';
                textEl.className = 'text-xs font-semibold text-[var(--amber)]';
            } else {
                dotEl.className = 'status-dot offline';
                textEl.textContent = 'Отключено';
                textEl.className = 'text-xs font-semibold text-[var(--fg-subtle)]';
            }
        }

        window.updateVideoInfo = function(vd) {
            if (!vd) {
                state.currentVideo = null;
                els.videoThumb.removeAttribute('src');
                els.videoThumb.classList.add('hidden');
                els.thumbPlaceholder.classList.remove('hidden');
                els.videoTitle.textContent = '—';
                els.videoAuthor.textContent = '—';
                els.currentTime.textContent = '0:00';
                els.timeLeft.textContent = '-0:00';
                els.progressFill.style.width = '0%';
                els.progressFill.classList.remove('paused');
                els.playStatusDot.className = 'status-dot offline';
                els.playStatusText.textContent = 'Ожидание видео';
                els.playStatusText.className = 'text-[11px] font-medium text-[var(--fg-muted)]';
                return;
            }
            const cur = Math.max(0, Number(vd.currentTime) || 0);
            const dur = Math.max(0, Number(vd.duration) || 0);
            const paused = Boolean(vd.paused);
            state.currentVideo = {
                ...vd,
                currentTime: cur,
                duration: dur,
                paused: paused,
                lastSync: performance.now()
            };
            let thumb = (vd.thumbnail || '').trim();
            if (!thumb && vd.videoId) {
                thumb = 'https://ytimg.com' + vd.videoId + '/mqdefault.jpg';
            }
            if (thumb) {
                if (els.videoThumb.getAttribute('src') !== thumb) {
                    els.videoThumb.src = thumb;
                }
            } else {
                els.videoThumb.classList.add('hidden');
                els.thumbPlaceholder.classList.remove('hidden');
            }
            els.videoTitle.textContent = vd.title || 'Неизвестно';
            els.videoAuthor.textContent = vd.author || 'Неизвестный автор';
            renderTimeAndProgress(cur, dur, paused);
            if (paused) {
                els.playStatusDot.className = 'status-dot waiting';
                els.playStatusText.textContent = 'На паузе';
                els.playStatusText.className = 'text-[11px] font-medium text-[var(--amber)]';
            } else {
                els.playStatusDot.className = 'status-dot online';
                els.playStatusText.textContent = 'Смотрит';
                els.playStatusText.className = 'text-[11px] font-medium text-[var(--green)]';
            }
        };

        function renderTimeAndProgress(cur, dur, paused) {
            const curSec = Math.floor(cur);
            const durSec = Math.floor(dur);
            const remSec = durSec > 0 ? Math.max(0, durSec - curSec) : 0;
            els.currentTime.textContent = formatTime(curSec);
            els.timeLeft.textContent = durSec > 0 ? ('-' + formatTime(remSec)) : '-0:00';
            if (dur > 0) {
                const pct = Math.min(100, Math.max(0, (cur / dur) * 100));
                els.progressFill.style.width = pct.toFixed(2) + '%';
                els.progressFill.classList.toggle('paused', paused);
            } else {
                els.progressFill.style.width = '0%';
            }
        }

        function formatTime(s) {
            const total = Math.max(0, Math.floor(Number(s) || 0));
            const h = Math.floor(total / 3600);
            const m = Math.floor((total % 3600) / 60);
            const sec = (total % 60).toString().padStart(2, '0');
            if (h > 0) {
                return h + ':' + m.toString().padStart(2, '0') + ':' + sec;
            }
            return m + ':' + sec;
        }

        window.addLog = function(msg, level) {
            const ml = state.logLevel;
            if (ml === 1 && level !== 'ERROR' && level !== 'IMPORTANT' && level !== 'WARNING') return;
            if (ml === 2 && level !== 'IMPORTANT' && level !== 'ERROR' && level !== 'WARNING') return;
            const ts = new Date().toLocaleTimeString('ru-RU', { hour12: false }).slice(0, 8);
            const lc = {
                INFO: 'text-[var(--fg-muted)]',
                IMPORTANT: 'text-[var(--blue)]',
                WARNING: 'text-[var(--amber)]',
                ERROR: 'text-[var(--red)]'
            };
            const cc = lc[level] || 'text-[var(--fg-muted)]';
            const entry = document.createElement('div');
            entry.className = 'flex gap-2 font-mono';
            entry.innerHTML = '<span class="text-[var(--fg-subtle)] shrink-0">[' + ts + ']</span><span class="' + cc + ' font-semibold uppercase text-[10px] shrink-0">' + level + '</span><span class="text-[var(--fg)] break-words">' + escapeHtml(msg) + '</span>';
            els.logsContainer.appendChild(entry);
            els.logsContainer.scrollTop = els.logsContainer.scrollHeight;
            while (els.logsContainer.children.length > 100) {
                els.logsContainer.removeChild(els.logsContainer.firstChild);
            }
        };

        function escapeHtml(t) {
            if (!t) return '';
            return t.replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
        }

        setInterval(() => {
            const v = state.currentVideo;
            if (state.running && v && v.duration > 0 && !v.paused) {
                const elapsed = Math.max(0, (performance.now() - v.lastSync) / 1000);
                const estimatedCur = Math.min(v.duration, v.currentTime + elapsed);
                renderTimeAndProgress(estimatedCur, v.duration, false);
            }
        }, 250);
    </script>
</body>
</html>"""

# ============================================================================
# Backend API (exposed to frontend via pywebview)
# ============================================================================

class Api:
    __slots__ = ('_app_ref', '_window')

    def __init__(self, app):
        self._app_ref = weakref.ref(app)
        self._window = None

    def _app(self):
        return self._app_ref()

    def get_config(self):
        app = self._app()
        return app.config if app else {}

    def get_app_icon(self):
        return get_app_icon_base64()

    def save_settings(self, config):
        app = self._app()
        if app:
            app.save_settings(config)

    def start_rpc(self):
        app = self._app()
        if app:
            app.start_rpc()

    def stop_rpc(self):
        app = self._app()
        if app:
            app.stop_rpc()

    def toggle_rpc(self):
        app = self._app()
        if app:
            app.toggle_rpc()

    def clear_logs(self):
        app = self._app()
        if app:
            app.clear_logs()

    def log(self, message, level="INFO"):
        app = self._app()
        if app:
            app.log(message, level)

    def update_rpc_state(self, running, discord_connected, extension_connected):
        js = f"window.updateRpcState({str(running).lower()}, {str(discord_connected).lower()}, {str(extension_connected).lower()});"
        try:
            if self._window:
                self._window.evaluate_js(js)
        except Exception:
            pass

    def update_video_info(self, video_data):
        js_data = json.dumps(video_data, ensure_ascii=False)
        js = f"window.updateVideoInfo({js_data});"
        try:
            if self._window:
                self._window.evaluate_js(js)
        except Exception:
            pass

    def open_github(self):
        webbrowser.open(GITHUB_URL)

# ============================================================================
# RPC Manager
# ============================================================================

class RPCManager:
    def __init__(self, api):
        self.api = api
        self.rpc = None
        self.connected = False
        self.current_video = None
        self.loop = None
        self.ws_server = None
        self.ws_clients = set()
        self.rpc_queue = queue.Queue()
        self.extension_connected = False
        self._running = False
        self._last_discord_state = None
        self._last_discord_update = 0

    @property
    def running(self):
        return self._running

    @running.setter
    def running(self, val):
        self._running = val
        self.api.update_rpc_state(val, self.connected, self.extension_connected)

    def format_time(self, s):
        if not s:
            return "0:00"
        try:
            sec = int(float(s))
            h = sec // 3600
            m = (sec % 3600) // 60
            rem_s = sec % 60
            if h > 0:
                return f"{h}:{m:02d}:{rem_s:02d}"
            return f"{m}:{rem_s:02d}"
        except Exception:
            return "0:00"

    def log(self, message, level="INFO"):
        self.api.log(message, level)

    def connect_discord(self):
        try:
            self.rpc = Presence(DEFAULT_CLIENT_ID)
            self.rpc.connect()
            self.connected = True
            self.log(LANG["status_discord_connected"], "IMPORTANT")
            self.api.update_rpc_state(self.running, True, self.extension_connected)
            return True
        except Exception as e:
            self.log(f"Discord error: {e}", "ERROR")
            self.connected = False
            self.api.update_rpc_state(self.running, False, self.extension_connected)
            return False

    def disconnect_discord(self):
        if self.rpc:
            try:
                self.rpc.clear()
                self.rpc.close()
            except Exception:
                pass
            self.rpc = None
        self.connected = False
        self._last_discord_state = None
        self.api.update_rpc_state(self.running, False, self.extension_connected)

    def update_presence(self, v, force_discord=False):
        if not self.connected or not self.rpc or not v:
            return
        # Всегда обновляем UI в окне приложения (плавный прогресс)
        self.api.update_video_info(v)
        p = int(float(v.get("currentTime") or 0))
        t = int(float(v.get("duration") or 0))
        rem = max(0, t - p)
        paused = bool(v.get("paused", False))
        vid = v.get("videoId") or v.get("title") or ""
        # Проверяем, нужно ли отправлять обновление в Discord (смена видео, смена паузы, или перемотка > 3 сек)
        now = time.time()
        prev = self._last_discord_state
        need_discord_update = force_discord or prev is None
        if prev is not None:
            expected_p = prev["p"] if prev["paused"] else prev["p"] + int(now - prev["ts"])
            if (
                prev["vid"] != vid
                or prev["paused"] != paused
                or abs(p - expected_p) >= 3
            ):
                need_discord_update = True
        if not need_discord_update:
            return
        thumb = (v.get("thumbnail") or "").strip()
        if not thumb and v.get("videoId"):
            thumb = f"https://ytimg.com{v['videoId']}/hqdefault.jpg"
        title = (v.get("title") or "Unknown").strip()
        author = (v.get("author") or "Unknown").strip()
        if paused:
            details_text = f"⏸ {title}"[:128]
            state_text = f"На паузе ({self.format_time(p)} / {self.format_time(t)}) • {author}"[:128]
        else:
            details_text = title[:128]
            state_text = f"{author} | YouTube Discord RPC"[:128]
        act = {
            "details": details_text,
            "state": state_text,
            "large_image": thumb,
            "large_url": GITHUB_URL,
            "large_text": "На паузе" if paused else "YouTube Discord RPC",
            "small_image": "youtube_icon",
            "small_text": "На паузе" if paused else "YouTube",
            "buttons": [{"label": "Watch on YouTube", "url": v.get("url", GITHUB_URL)}],
        }
        # Таймер в Discord ставим только когда видео ИГРАЕТ (на паузе таймер не передаём, чтобы он не тикал дальше)
        if not paused and t > 0:
            start_ts = int((now - p) * 1000)
            act["start"] = start_ts
            act["end"] = start_ts + t * 1000
        try:
            self.rpc.update(**act)
            self._last_discord_state = {"vid": vid, "paused": paused, "p": p, "ts": now}
            s = LANG["video_paused"] if paused else LANG["video_playing"]
            self.log(f"{s} {title} ({self.format_time(p)}/{self.format_time(t)})", "IMPORTANT")
        except Exception as e:
            if "rate limited" not in str(e).lower():
                self.log(f"RPC error: {e}", "ERROR")

    def process_rpc_queue(self):
        latest_item = None
        try:
            while True:
                latest_item = self.rpc_queue.get_nowait()
        except queue.Empty:
            pass
        if latest_item is not None:
            v, force = latest_item
            self.update_presence(v, force_discord=force)

    async def ws_handler(self, ws):
        self.ws_clients.add(ws)
        self.extension_connected = True
        self.api.update_rpc_state(self.running, self.connected, True)
        self.log(LANG["status_extension_connected"], "IMPORTANT")
        try:
            async for msg in ws:
                try:
                    d = json.loads(msg)
                    msg_type = d.get("type")
                    data = d.get("data") or {}
                    if msg_type == "VIDEO_INFO":
                        self.current_video = dict(data)
                        if self.current_video:
                            self.rpc_queue.put((dict(self.current_video), True))
                    elif msg_type == "VIDEO_PROGRESS":
                        if self.current_video:
                            prev_paused = bool(self.current_video.get("paused", False))
                            self.current_video.update(data)
                            new_paused = bool(self.current_video.get("paused", False))
                            self.rpc_queue.put((dict(self.current_video), prev_paused != new_paused))
                    elif msg_type in ("VIDEO_PAUSE", "VIDEO_PLAY"):
                        if self.current_video:
                            self.current_video.update(data)
                            self.current_video["paused"] = (msg_type == "VIDEO_PAUSE")
                            self.rpc_queue.put((dict(self.current_video), True))
                except Exception as e:
                    self.log(f"WS error: {e}", "ERROR")
        finally:
            self.ws_clients.discard(ws)
            self.extension_connected = len(self.ws_clients) > 0
            self.api.update_rpc_state(self.running, self.connected, self.extension_connected)
            if not self.extension_connected:
                self.log("Расширение отключено", "WARNING")

    async def start_ws(self):
        try:
            self.ws_server = await websockets.serve(self.ws_handler, "localhost", 8765)
            self.log("WS server on ws://localhost:8765", "IMPORTANT")
            await self.ws_server.wait_closed()
        except OSError as e:
            if "address already in use" in str(e).lower():
                self.log(LANG["port_in_use"], "ERROR")
            else:
                self.log(f"WS error: {e}", "ERROR")
        except Exception as e:
            self.log(f"WS error: {e}", "ERROR")

    def run_ws(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self.start_ws())
        except Exception as e:
            self.log(f"WS error: {e}", "ERROR")

    def start(self):
        if self.connect_discord():
            self.running = True
            threading.Thread(target=self.run_ws, daemon=True).start()
            threading.Thread(target=self._process_queue_loop, daemon=True).start()
            return True
        return False

    def _process_queue_loop(self):
        while self.running:
            self.process_rpc_queue()
            time.sleep(0.25)

    def stop(self):
        self.running = False
        self.disconnect_discord()
        if self.ws_server and self.loop:
            try:
                self.loop.call_soon_threadsafe(self.ws_server.close)
            except Exception:
                pass

# ============================================================================
# Main Application
# ============================================================================

class YouTubeRPCApp:
    def __init__(self):
        self.config = load_config()
        self.rpc_manager = None
        self.running = False
        self.window = None
        self.tray_icon = None
        self.api = Api(self)
        self._force_exit = False

    def log(self, message, level="INFO"):
        js = f"window.addLog({json.dumps(message, ensure_ascii=False)}, {json.dumps(level)});"
        try:
            if self.window:
                self.window.evaluate_js(js)
        except Exception:
            pass

    def clear_logs(self):
        pass

    def save_settings(self, config):
        self.config = config
        save_config(config)
        set_autostart(config.get("auto_start", False))

    def start_rpc(self):
        if self.running:
            return
        self.rpc_manager = RPCManager(self.api)
        ok = self.rpc_manager.start()
        if ok:
            self.running = True
            self.update_tray(True)
            self.api.update_rpc_state(True, self.rpc_manager.connected, self.rpc_manager.extension_connected)
            self.log(LANG["started"], "IMPORTANT")
        else:
            self.running = False
            self.update_tray(False)
            self.log("Не удалось запустить RPC", "ERROR")

    def stop_rpc(self):
        if self.rpc_manager:
            self.rpc_manager.stop()
            self.rpc_manager = None
        self.running = False
        self.update_tray(False)
        self.api.update_rpc_state(False, False, False)
        self.log(LANG["stopped"], "IMPORTANT")

    def toggle_rpc(self):
        if self.running:
            self.stop_rpc()
        else:
            self.start_rpc()

    def create_tray_image(self, running=True):
        for name in ("icon.png", "icon.ico"):
            path = get_resource_path(name)
            if os.path.exists(path):
                try:
                    return Image.open(path).resize((64, 64))
                except Exception:
                    pass
        img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = "#ff0033" if running else "#666666"
        d.polygon([(20, 16), (20, 48), (48, 32)], fill=c)
        d.rounded_rectangle([8, 8, 56, 56], radius=12, outline=c, width=3)
        return img

    def setup_tray(self):
        if not HAS_TRAY:
            return
        menu = pystray.Menu(
            pystray.MenuItem(LANG["tray_show"], lambda icon, item: self.show_window(), default=True),
            pystray.MenuItem(LANG["tray_hide"], lambda icon, item: self.hide_window()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(LANG["tray_exit"], lambda icon, item: self.quit_app())
        )
        self.tray_icon = pystray.Icon("yt_rpc", self.create_tray_image(False), "YouTube Discord RPC", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def update_tray(self, run):
        if self.tray_icon:
            self.tray_icon.icon = self.create_tray_image(run)
            self.tray_icon.title = f"YouTube Discord RPC - {LANG['tray_running'] if run else LANG['tray_stopped']}"

    def show_window(self):
        try:
            self.window.show()
            self.window.restore()
        except Exception:
            pass

    def hide_window(self):
        try:
            self.window.hide()
        except Exception:
            pass

    def quit_app(self):
        self._force_exit = True
        def _shutdown():
            try:
                if self.rpc_manager:
                    self.rpc_manager.stop()
            except Exception:
                pass
            try:
                if self.tray_icon:
                    self.tray_icon.visible = False
                    self.tray_icon.stop()
            except Exception:
                pass
            try:
                if self.window:
                    self.window.destroy()
            except Exception:
                pass
            os._exit(0)
        threading.Thread(target=_shutdown, daemon=True).start()

    def on_closing(self):
        if not self._force_exit and self.config.get("minimize_to_tray", False) and HAS_TRAY:
            self.hide_window()
            return False
        self.quit_app()
        return False

def main():
    app = YouTubeRPCApp()
    api = app.api
    window = webview.create_window(
        title="YouTube Discord RPC",
        html=HTML_UI,
        width=480,
        height=560,
        resizable=False,
        js_api=api,
    )
    app.window = window
    api._window = window
    window.events.closing += app.on_closing
    if app.config.get("auto_start", False):
        threading.Timer(0.8, app.start_rpc).start()
    app.setup_tray()
    webview.start(debug=False)

if __name__ == "__main__":
    main()