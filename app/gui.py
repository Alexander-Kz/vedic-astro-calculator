#!/usr/bin/env python3
"""
Vedic Astrology Calculator — macOS GUI
========================================
customtkinter app: enter birth data → get LLM-optimized markdown files.
Features: city autocomplete, auto-timezone, detail periods, Russian tooltips.
"""

import re
import subprocess
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

# Allow running as `python app/gui.py` from project root or as bundled app
if __name__ == "__main__":
    _here = Path(__file__).resolve().parent
    if str(_here.parent) not in sys.path:
        sys.path.insert(0, str(_here.parent))

from app.engine import calculate_all, vimshottari_timeline, parse_time_to_utc
from app.export import generate_full_md, generate_dasha_detail_md, save_prompt_file
from app.tooltips import help_button
from app.astro_geo import AstroGeo

# ─── Theme ────────────────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

DOWNLOADS = Path.home() / "Downloads"

TIMEZONE_PRESETS = [
    "UTC-12:00", "UTC-11:00", "UTC-10:00", "UTC-09:00", "UTC-08:00",
    "UTC-07:00", "UTC-06:00", "UTC-05:00", "UTC-04:00", "UTC-03:00",
    "UTC-02:00", "UTC-01:00", "UTC+00:00",
    "UTC+01:00", "UTC+02:00", "UTC+03:00", "UTC+03:30", "UTC+04:00",
    "UTC+04:30", "UTC+05:00", "UTC+05:30", "UTC+05:45", "UTC+06:00",
    "UTC+06:30", "UTC+07:00", "UTC+08:00", "UTC+09:00", "UTC+09:30",
    "UTC+10:00", "UTC+11:00", "UTC+12:00", "UTC+13:00", "UTC+14:00",
]

DASHA_DESCRIPTIONS = {
    1: "Главные периоды по 6–20 лет (~10 событий)",
    2: "Подпериоды по 1–3 года (~90 событий)",
    3: "Под-подпериоды по 2–9 мес. Нужен диапазон дат.",
    4: "Недельная детализация по 1–4 нед. Нужен диапазон.",
    5: "Дневная детализация по 1–5 дней. Узкий диапазон.",
}

# ─── Colors ───────────────────────────────────────────────────────────────────

COL_ACCENT = "#c9a55a"
COL_ACCENT_HOVER = "#d9b86a"
COL_DIVIDER = "#2a2d3e"
COL_MUTED = "#6b7084"
COL_HEADER = "#c9a55a"
COL_SUCCESS = "#4CAF50"
COL_ERROR = "#FF6B6B"
COL_WARN = "#FFAA44"
COL_INFO = "#88AAFF"


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Vedic Astrology Calculator")

        w, h = 1060, 760
        x = (self.winfo_screenwidth() - w) // 2
        y = max(0, (self.winfo_screenheight() - h) // 2 - 30)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(960, 700)
        self.resizable(True, True)

        self._calc_thread = None
        self._output_paths = []
        self._city_dropdown = None
        self._selected_city = None
        self._tz_auto_info = None

        try:
            self.geo = AstroGeo()
        except FileNotFoundError:
            self.geo = None

        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True)

        self._build_input_screen()

    # ─── Helpers ──────────────────────────────────────────────────────────────

    def _section_header(self, parent, text, help_key=None, subtitle=None):
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(14, 6))

        ctk.CTkLabel(
            header, text=text,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COL_HEADER,
        ).pack(side="left")

        if subtitle:
            ctk.CTkLabel(
                header, text=subtitle,
                font=ctk.CTkFont(size=10), text_color=COL_MUTED,
            ).pack(side="left", padx=(8, 0))

        if help_key:
            help_button(header, help_key).pack(side="left", padx=(6, 0))

        return header

    def _divider(self, parent):
        ctk.CTkFrame(parent, height=1, fg_color=COL_DIVIDER).pack(
            fill="x", padx=12, pady=6)

    # ─── Input Screen ─────────────────────────────────────────────────────────

    def _build_input_screen(self):
        for w in self.container.winfo_children():
            w.destroy()
        self._city_dropdown = None
        self._selected_city = None
        self._tz_auto_info = None

        # ── Title (top) ──
        title_area = ctk.CTkFrame(self.container, fg_color="transparent")
        title_area.pack(side="top", fill="x", padx=28, pady=(16, 10))

        ctk.CTkLabel(
            title_area, text="✦  Ведический Астрологический Калькулятор  ✦",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack()
        ctk.CTkLabel(
            title_area,
            text="Сидерический  ·  True Chitrapaksha  ·  Целые знаки",
            font=ctk.CTkFont(size=11), text_color=COL_MUTED,
        ).pack(pady=(2, 0))

        # ── Bottom bar (packed BEFORE content to guarantee visibility) ──
        self.bottom_bar = ctk.CTkFrame(self.container, fg_color="transparent")
        self.bottom_bar.pack(side="bottom", fill="x", padx=28, pady=(4, 16))

        self.error_label = ctk.CTkLabel(
            self.bottom_bar, text="", text_color=COL_ERROR,
            font=ctk.CTkFont(size=12), wraplength=700,
        )
        self.error_label.pack(pady=(0, 4))

        self.calc_btn = ctk.CTkButton(
            self.bottom_bar, text="✦  Рассчитать",
            font=ctk.CTkFont(size=16, weight="bold"),
            height=46, corner_radius=10,
            fg_color=COL_ACCENT, hover_color=COL_ACCENT_HOVER,
            text_color="#1a1a1a",
            command=self._on_calculate,
        )
        self.calc_btn.pack(fill="x", padx=180)

        # ── Two-column content (fills remaining space) ──
        content = ctk.CTkFrame(self.container, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=28, pady=(0, 4))
        content.grid_columnconfigure(0, weight=1, uniform="col")
        content.grid_columnconfigure(1, weight=1, uniform="col")
        content.grid_rowconfigure(0, weight=1)

        left_card = ctk.CTkFrame(content, corner_radius=12)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        right_card = ctk.CTkFrame(content, corner_radius=12)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        self._build_birth_data_section(left_card)
        self._build_settings_section(right_card)

    # ── Birth Data (Left Card) ────────────────────────────────────────────────

    def _build_birth_data_section(self, parent):
        self._section_header(parent, "Данные рождения")

        grid = ctk.CTkFrame(parent, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        grid.grid_columnconfigure(1, weight=1)

        self.entries = {}
        fields = [
            ("name", "Имя", "John Doe"),
            ("birth_date", "Дата", "01/01/1990"),
            ("birth_time", "Время", "12:00"),
        ]

        row = 0
        for key, label, ph in fields:
            ctk.CTkLabel(
                grid, text=label, anchor="w",
                font=ctk.CTkFont(size=13),
            ).grid(row=row, column=0, sticky="w", pady=(0, 8), padx=(0, 10))
            e = ctk.CTkEntry(grid, placeholder_text=ph, height=32)
            e.grid(row=row, column=1, sticky="ew", pady=(0, 8))
            self.entries[key] = e
            row += 1

        # City
        city_lbl = ctk.CTkFrame(grid, fg_color="transparent")
        city_lbl.grid(row=row, column=0, sticky="w", pady=(0, 8), padx=(0, 10))
        ctk.CTkLabel(
            city_lbl, text="Город", anchor="w",
            font=ctk.CTkFont(size=13),
        ).pack(side="left")
        if self.geo:
            help_button(city_lbl, "city_search").pack(side="left", padx=(4, 0))

        self.city_entry = ctk.CTkEntry(grid, placeholder_text="Moscow", height=32)
        self.city_entry.grid(row=row, column=1, sticky="ew", pady=(0, 8))
        if self.geo:
            self.city_entry.bind("<KeyRelease>", self._on_city_key)
            self.city_entry.bind("<FocusOut>",
                                lambda e: self.after(200, self._hide_city_dropdown))
        row += 1

        # Lat/Lon on same row
        ctk.CTkLabel(
            grid, text="Координаты", anchor="w",
            font=ctk.CTkFont(size=13),
        ).grid(row=row, column=0, sticky="w", pady=(0, 8), padx=(0, 10))

        coord_row = ctk.CTkFrame(grid, fg_color="transparent")
        coord_row.grid(row=row, column=1, sticky="ew", pady=(0, 8))

        self.lat_entry = ctk.CTkEntry(
            coord_row, placeholder_text="55.7558 (шир.)", height=32)
        self.lat_entry.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.entries["latitude"] = self.lat_entry

        self.lon_entry = ctk.CTkEntry(
            coord_row, placeholder_text="37.6173 (долг.)", height=32)
        self.lon_entry.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.entries["longitude"] = self.lon_entry
        row += 1

        # Verify warning
        self.verify_label = ctk.CTkLabel(
            grid, text="",
            font=ctk.CTkFont(size=10), text_color=COL_WARN,
            wraplength=380, anchor="w", justify="left",
        )
        self.verify_label.grid(row=row, column=0, columnspan=2, sticky="w",
                               pady=(0, 4))
        row += 1

        # Timezone
        tz_lbl = ctk.CTkFrame(grid, fg_color="transparent")
        tz_lbl.grid(row=row, column=0, sticky="w", pady=(0, 8), padx=(0, 10))
        ctk.CTkLabel(
            tz_lbl, text="Пояс", anchor="w",
            font=ctk.CTkFont(size=13),
        ).pack(side="left")
        help_button(tz_lbl, "timezone").pack(side="left", padx=(4, 0))

        self.tz_var = ctk.StringVar(value="UTC+03:00")
        self.tz_menu = ctk.CTkComboBox(
            grid, values=TIMEZONE_PRESETS, variable=self.tz_var,
            state="normal", height=32,
        )
        self.tz_menu.grid(row=row, column=1, sticky="ew", pady=(0, 8))
        row += 1

        # TZ auto info
        self.tz_info_label = ctk.CTkLabel(
            grid, text="",
            font=ctk.CTkFont(size=10), text_color=COL_INFO,
            wraplength=380, anchor="w", justify="left",
        )
        self.tz_info_label.grid(row=row, column=0, columnspan=2, sticky="w",
                                pady=(0, 2))

    # ── City Autocomplete ─────────────────────────────────────────────────────

    def _on_city_key(self, event):
        if event.keysym in ("Up", "Down", "Left", "Right", "Shift_L",
                            "Shift_R", "Control_L", "Control_R",
                            "Alt_L", "Alt_R", "Tab"):
            return
        query = self.city_entry.get().strip()
        if len(query) < 2 or not self.geo:
            self._hide_city_dropdown()
            return
        results = self.geo.search(query, limit=8, cis_first=True)
        if results:
            self._show_city_dropdown(results)
        else:
            self._hide_city_dropdown()

    def _show_city_dropdown(self, results):
        self._hide_city_dropdown()

        self._city_dropdown = ctk.CTkToplevel(self)
        self._city_dropdown.overrideredirect(True)
        self._city_dropdown.attributes("-topmost", True)

        x = self.city_entry.winfo_rootx()
        y = self.city_entry.winfo_rooty() + self.city_entry.winfo_height() + 2
        w = self.city_entry.winfo_width()

        dropdown_frame = ctk.CTkFrame(self._city_dropdown, corner_radius=6)
        dropdown_frame.pack(fill="both", expand=True)

        for city in results:
            display = self.geo.format_for_display(city)
            tz_short = city.get("timezone", "").split("/")[-1].replace("_", " ")
            text = f"{display}  [{tz_short}]"

            btn = ctk.CTkButton(
                dropdown_frame, text=text, anchor="w",
                fg_color="transparent", hover_color="gray25",
                font=ctk.CTkFont(size=12), height=28,
                command=lambda c=city: self._select_city(c),
            )
            btn.pack(fill="x", padx=3, pady=1)

        h = min(len(results) * 32 + 6, 260)
        self._city_dropdown.geometry(f"{w}x{h}+{x}+{y}")

    def _hide_city_dropdown(self):
        if self._city_dropdown:
            try:
                self._city_dropdown.destroy()
            except Exception:
                pass
            self._city_dropdown = None

    def _select_city(self, city):
        self._hide_city_dropdown()
        self._selected_city = city

        self.city_entry.delete(0, "end")
        self.city_entry.insert(0, city["name"])

        self.lat_entry.delete(0, "end")
        self.lat_entry.insert(0, str(round(city["latitude"], 4)))
        self.lon_entry.delete(0, "end")
        self.lon_entry.insert(0, str(round(city["longitude"], 4)))

        self.verify_label.configure(
            text="⚠ Перепроверьте координаты и часовой пояс: astro.com/atlas"
        )
        self._auto_determine_timezone(city["latitude"], city["longitude"])

    def _auto_determine_timezone(self, lat, lon):
        if not self.geo:
            return

        bd = self.entries["birth_date"].get().strip()
        if not bd:
            bd = self.entries["birth_date"].cget("placeholder_text") or ""
        bt = self.entries["birth_time"].get().strip()
        if not bt:
            bt = self.entries["birth_time"].cget("placeholder_text") or ""

        try:
            dd, mm, yyyy = bd.split("/")
            year, month, day = int(yyyy), int(mm), int(dd)
        except (ValueError, AttributeError):
            year, month, day = datetime.now().year, 1, 1

        try:
            hh, mi = bt.split(":")
            hour, minute = int(hh), int(mi)
        except (ValueError, AttributeError):
            hour, minute = 12, 0

        try:
            info = self.geo.get_birth_time_info(lat, lon, year, month, day,
                                                hour, minute)
            self._tz_auto_info = info

            offset_str = info["utc_offset_str"]
            self.tz_var.set(f"UTC{offset_str}")

            abbr = info.get("tz_abbreviation", "")
            dst_note = " (летнее время)" if info.get("dst_active") else ""
            reliability = info.get("reliability", "")
            rel_note = ""
            if reliability == "medium":
                rel_note = " — точность средняя (до 1970)"
            elif reliability == "low":
                rel_note = " — низкая точность (до 1930), проверьте"

            self.tz_info_label.configure(
                text=f"ℹ Авто: UTC{offset_str} ({abbr}){dst_note}{rel_note}"
            )
        except Exception:
            self.tz_info_label.configure(text="")

    # ── Settings (Right Card) ─────────────────────────────────────────────────

    def _build_settings_section(self, parent):
        self._right_card = parent

        self._build_dasha_subsection(parent)
        self._divider(parent)
        self._build_detail_periods_subsection(parent)
        self._divider(parent)
        self._build_advanced_subsection(parent)
        self._divider(parent)
        self._build_output_subsection(parent)

    # ── Dasha Level ───────────────────────────────────────────────────────────

    def _build_dasha_subsection(self, parent):
        self._section_header(parent, "Уровень Даши", help_key="dasha_level")

        self.dasha_depth_var = ctk.StringVar(value="2 - Antardasha")
        ctk.CTkComboBox(
            parent,
            values=[
                "1 - Mahadasha",
                "2 - Antardasha",
                "3 - Pratyantara",
                "4 - Sookshma",
                "5 - Prana",
            ],
            variable=self.dasha_depth_var,
            state="readonly", height=32,
            command=self._on_dasha_depth_changed,
        ).pack(fill="x", padx=16, pady=(0, 2))

        self.dasha_desc_label = ctk.CTkLabel(
            parent, text=DASHA_DESCRIPTIONS[2],
            font=ctk.CTkFont(size=10), text_color=COL_MUTED,
            wraplength=380, anchor="w", justify="left",
        )
        self.dasha_desc_label.pack(padx=16, pady=(0, 2), anchor="w")

    def _on_dasha_depth_changed(self, value):
        depth = int(value[0])
        self.dasha_desc_label.configure(text=DASHA_DESCRIPTIONS.get(depth, ""))

    # ── Detail Periods ────────────────────────────────────────────────────────

    def _build_detail_periods_subsection(self, parent):
        self._section_header(parent, "Детализация периодов",
                             help_key="detail_periods", subtitle="опционально")

        self.periods_container = ctk.CTkFrame(parent, fg_color="transparent")
        self.periods_container.pack(fill="x", padx=12)

        self.detail_periods = []

        ctrl_row = ctk.CTkFrame(parent, fg_color="transparent")
        ctrl_row.pack(fill="x", padx=16, pady=(2, 4))

        self.add_period_btn = ctk.CTkButton(
            ctrl_row, text="+ Добавить период", width=145, height=28,
            fg_color="gray30", hover_color="gray40",
            font=ctk.CTkFont(size=11),
            command=self._add_detail_period,
        )
        self.add_period_btn.pack(side="left")

        self.append_to_main_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            ctrl_row, text="К осн. файлу",
            variable=self.append_to_main_var,
            font=ctk.CTkFont(size=11), height=24, checkbox_width=18,
            checkbox_height=18,
        ).pack(side="left", padx=(12, 0))

        self.embed_prompt_detail_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            parent, text="Промпт в доп. файлы детализации",
            variable=self.embed_prompt_detail_var,
            font=ctk.CTkFont(size=11), height=24, checkbox_width=18,
            checkbox_height=18,
        ).pack(padx=16, pady=(0, 2), anchor="w")

    def _add_detail_period(self):
        if len(self.detail_periods) >= 5:
            return

        idx = len(self.detail_periods)
        today = datetime.now()
        default_from = today.strftime("%d/%m/%Y")
        default_to = (today + timedelta(days=365)).strftime("%d/%m/%Y")

        period_frame = ctk.CTkFrame(self.periods_container, corner_radius=8)
        period_frame.pack(fill="x", padx=2, pady=2)

        # Compact single-row: From/To/Level/Remove
        inner = ctk.CTkFrame(period_frame, fg_color="transparent")
        inner.pack(fill="x", padx=8, pady=6)

        lbl = ctk.CTkLabel(
            inner, text=f"#{idx + 1}",
            font=ctk.CTkFont(size=11, weight="bold"), width=24,
        )
        lbl.pack(side="left")

        from_entry = ctk.CTkEntry(
            inner, placeholder_text=default_from, width=90, height=28,
            font=ctk.CTkFont(size=11))
        from_entry.pack(side="left", padx=(4, 2))

        ctk.CTkLabel(inner, text="–", font=ctk.CTkFont(size=11),
                     width=10).pack(side="left")

        to_entry = ctk.CTkEntry(
            inner, placeholder_text=default_to, width=90, height=28,
            font=ctk.CTkFont(size=11))
        to_entry.pack(side="left", padx=(2, 6))

        depth_var = ctk.StringVar(value="3 - Pratyantara")
        ctk.CTkComboBox(
            inner,
            values=["3 - Pratyantara", "4 - Sookshma", "5 - Prana"],
            variable=depth_var, width=130, height=28, state="readonly",
            font=ctk.CTkFont(size=11),
        ).pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            inner, text="✕", width=24, height=24,
            fg_color="gray40", hover_color="#CC4444",
            font=ctk.CTkFont(size=11),
            command=lambda: self._remove_detail_period(period_frame),
        ).pack(side="right")

        period = {
            "frame": period_frame,
            "from": from_entry,
            "to": to_entry,
            "depth_var": depth_var,
            "label": lbl,
        }
        self.detail_periods.append(period)

        if len(self.detail_periods) >= 5:
            self.add_period_btn.configure(state="disabled")

    def _remove_detail_period(self, period_frame):
        self.detail_periods = [
            p for p in self.detail_periods if p["frame"] != period_frame
        ]
        period_frame.destroy()

        if len(self.detail_periods) < 5:
            self.add_period_btn.configure(state="normal")

        for i, p in enumerate(self.detail_periods):
            p["label"].configure(text=f"#{i + 1}")

    # ── Advanced Options (collapsible) ────────────────────────────────────────

    def _build_advanced_subsection(self, parent):
        self.advanced_visible = False

        self.advanced_toggle_btn = ctk.CTkButton(
            parent, text="▶  Дополнительно",
            fg_color="transparent", hover_color="gray25",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COL_MUTED, anchor="w", height=28,
            command=self._toggle_advanced,
        )
        self.advanced_toggle_btn.pack(fill="x", padx=12, pady=2)

        self.advanced_frame = ctk.CTkFrame(parent, fg_color="transparent")
        # Not packed initially — hidden

        # Transit range
        transit_header = ctk.CTkFrame(self.advanced_frame, fg_color="transparent")
        transit_header.pack(fill="x", padx=4, pady=(4, 2))
        ctk.CTkLabel(
            transit_header, text="Транзиты",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(side="left")
        help_button(transit_header, "transit_range").pack(side="left", padx=(4, 0))

        today = datetime.now()
        t_from = (today - timedelta(days=5 * 365)).strftime("%d/%m/%Y")
        t_to = (today + timedelta(days=5 * 365)).strftime("%d/%m/%Y")

        transit_row = ctk.CTkFrame(self.advanced_frame, fg_color="transparent")
        transit_row.pack(fill="x", padx=4, pady=2)
        ctk.CTkLabel(transit_row, text="От", width=24,
                     font=ctk.CTkFont(size=11)).pack(side="left")
        self.transit_from_entry = ctk.CTkEntry(
            transit_row, placeholder_text=t_from, width=95, height=28)
        self.transit_from_entry.pack(side="left", padx=(2, 8))
        ctk.CTkLabel(transit_row, text="До", width=24,
                     font=ctk.CTkFont(size=11)).pack(side="left")
        self.transit_to_entry = ctk.CTkEntry(
            transit_row, placeholder_text=t_to, width=95, height=28)
        self.transit_to_entry.pack(side="left", padx=2)

        ctk.CTkLabel(
            self.advanced_frame, text="По умолчанию: ±5 лет от сегодня",
            font=ctk.CTkFont(size=9), text_color=COL_MUTED,
        ).pack(padx=4, anchor="w")

        # Tajaka range
        taj_header = ctk.CTkFrame(self.advanced_frame, fg_color="transparent")
        taj_header.pack(fill="x", padx=4, pady=(8, 2))
        ctk.CTkLabel(
            taj_header, text="Таджака / Титхи Правеша",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(side="left")
        help_button(taj_header, "tajaka_range").pack(side="left", padx=(4, 0))

        current_year = datetime.now().year
        taj_row = ctk.CTkFrame(self.advanced_frame, fg_color="transparent")
        taj_row.pack(fill="x", padx=4, pady=2)
        ctk.CTkLabel(taj_row, text="С года", width=44,
                     font=ctk.CTkFont(size=11)).pack(side="left")
        self.tajaka_from_entry = ctk.CTkEntry(
            taj_row, placeholder_text=str(current_year - 10),
            width=60, height=28)
        self.tajaka_from_entry.pack(side="left", padx=(2, 8))
        ctk.CTkLabel(taj_row, text="По год", width=44,
                     font=ctk.CTkFont(size=11)).pack(side="left")
        self.tajaka_to_entry = ctk.CTkEntry(
            taj_row, placeholder_text=str(current_year + 10),
            width=60, height=28)
        self.tajaka_to_entry.pack(side="left", padx=2)

        ctk.CTkLabel(
            self.advanced_frame, text="По умолчанию: ±10 лет от текущего года",
            font=ctk.CTkFont(size=9), text_color=COL_MUTED,
        ).pack(padx=4, pady=(0, 4), anchor="w")

    def _toggle_advanced(self):
        self.advanced_visible = not self.advanced_visible
        if self.advanced_visible:
            self.advanced_frame.pack(
                fill="x", padx=16, pady=(2, 2),
                after=self.advanced_toggle_btn,
            )
            self.advanced_toggle_btn.configure(text="▼  Дополнительно")
        else:
            self.advanced_frame.pack_forget()
            self.advanced_toggle_btn.configure(text="▶  Дополнительно")

    # ── Output ────────────────────────────────────────────────────────────────

    def _build_output_subsection(self, parent):
        self._section_header(parent, "Сохранение", help_key="save_location")

        path_row = ctk.CTkFrame(parent, fg_color="transparent")
        path_row.pack(fill="x", padx=16, pady=(0, 4))

        self.save_path_entry = ctk.CTkEntry(path_row, height=32)
        self.save_path_entry.insert(0, str(DOWNLOADS))
        self.save_path_entry.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            path_row, text="Обзор", width=65, height=32,
            fg_color="gray30", hover_color="gray40",
            command=self._browse_save,
        ).pack(side="left", padx=(6, 0))

        check_row = ctk.CTkFrame(parent, fg_color="transparent")
        check_row.pack(fill="x", padx=16, pady=(2, 12))

        self.embed_prompt_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            check_row, text="Промпт для LLM",
            variable=self.embed_prompt_var,
            font=ctk.CTkFont(size=11), height=24, checkbox_width=18,
            checkbox_height=18,
        ).pack(side="left")

        self.save_prompt_separate_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            check_row, text="Промпт отдельным файлом",
            variable=self.save_prompt_separate_var,
            font=ctk.CTkFont(size=11), height=24, checkbox_width=18,
            checkbox_height=18,
        ).pack(side="left", padx=(12, 0))

    def _browse_save(self):
        current = self.save_path_entry.get().strip()
        folder = filedialog.askdirectory(
            initialdir=current if current and Path(current).exists()
            else str(DOWNLOADS)
        )
        if folder:
            self.save_path_entry.delete(0, "end")
            self.save_path_entry.insert(0, folder)

    # ─── Validation ───────────────────────────────────────────────────────────

    def _validate(self):
        vals = {}
        for key, entry in self.entries.items():
            v = entry.get().strip()
            if not v:
                v = entry.cget("placeholder_text") or ""
                # strip hints like "(шир.)" from placeholder
                v = re.sub(r"\s*\(.*?\)\s*$", "", v).strip()
            vals[key] = v

        city_val = self.city_entry.get().strip()
        if not city_val:
            city_val = self.city_entry.cget("placeholder_text") or ""
        vals["city"] = city_val

        if not vals["name"]:
            return None, "Введите имя."

        if not re.match(r"^\d{2}/\d{2}/\d{4}$", vals["birth_date"]):
            return None, "Дата рождения: ДД/ММ/ГГГГ."
        try:
            dd, mm, yyyy = vals["birth_date"].split("/")
            datetime(int(yyyy), int(mm), int(dd))
        except ValueError:
            return None, "Некорректная дата рождения."

        if not re.match(r"^\d{1,2}:\d{2}$", vals["birth_time"]):
            return None, "Время рождения: ЧЧ:ММ (24ч)."
        hh, mi = vals["birth_time"].split(":")
        if not (0 <= int(hh) <= 23 and 0 <= int(mi) <= 59):
            return None, "Некорректное время рождения."

        try:
            vals["latitude"] = float(vals["latitude"])
            if not (-90 <= vals["latitude"] <= 90):
                return None, "Широта: от -90 до 90."
        except ValueError:
            return None, "Широта должна быть числом."

        try:
            vals["longitude"] = float(vals["longitude"])
            if not (-180 <= vals["longitude"] <= 180):
                return None, "Долгота: от -180 до 180."
        except ValueError:
            return None, "Долгота должна быть числом."

        tz_raw = self.tz_var.get().strip()
        tz_str = tz_raw.replace("UTC", "")
        if not tz_str:
            tz_str = "+00:00"
        vals["timezone"] = tz_str

        depth_str = self.dasha_depth_var.get()
        vals["dasha_levels"] = int(depth_str[0])

        vals["detail_periods"] = []
        for p in self.detail_periods:
            pf = p["from"].get().strip() or p["from"].cget(
                "placeholder_text") or ""
            pt = p["to"].get().strip() or p["to"].cget(
                "placeholder_text") or ""
            pd = int(p["depth_var"].get()[0])

            if pf and not re.match(r"^\d{2}/\d{2}/\d{4}$", pf):
                return None, "Период «От» должен быть ДД/ММ/ГГГГ."
            if pt and not re.match(r"^\d{2}/\d{2}/\d{4}$", pt):
                return None, "Период «До» должен быть ДД/ММ/ГГГГ."

            vals["detail_periods"].append(
                {"from": pf, "to": pt, "depth": pd})

        vals["append_to_main"] = self.append_to_main_var.get()
        vals["embed_prompt"] = self.embed_prompt_var.get()
        vals["embed_prompt_detail"] = self.embed_prompt_detail_var.get()
        vals["save_prompt_separate"] = self.save_prompt_separate_var.get()

        vals["transit_from"] = None
        vals["transit_to"] = None
        if self.advanced_visible:
            tf = self.transit_from_entry.get().strip()
            tt = self.transit_to_entry.get().strip()
            if not tf:
                tf = self.transit_from_entry.cget("placeholder_text") or ""
            if not tt:
                tt = self.transit_to_entry.cget("placeholder_text") or ""
            if tf:
                if not re.match(r"^\d{2}/\d{2}/\d{4}$", tf):
                    return None, "Транзит «От» должен быть ДД/ММ/ГГГГ."
                vals["transit_from"] = tf
            if tt:
                if not re.match(r"^\d{2}/\d{2}/\d{4}$", tt):
                    return None, "Транзит «До» должен быть ДД/ММ/ГГГГ."
                vals["transit_to"] = tt

        vals["tajaka_from_year"] = None
        vals["tajaka_to_year"] = None
        if self.advanced_visible:
            tjf = self.tajaka_from_entry.get().strip()
            tjt = self.tajaka_to_entry.get().strip()
            if not tjf:
                tjf = self.tajaka_from_entry.cget("placeholder_text") or ""
            if not tjt:
                tjt = self.tajaka_to_entry.cget("placeholder_text") or ""
            if tjf:
                try:
                    vals["tajaka_from_year"] = int(tjf)
                except ValueError:
                    return None, "Таджака «С года» должен быть числом."
            if tjt:
                try:
                    vals["tajaka_to_year"] = int(tjt)
                except ValueError:
                    return None, "Таджака «По год» должен быть числом."

        save_path = self.save_path_entry.get().strip()
        if not save_path:
            save_path = str(DOWNLOADS)
        vals["save_path"] = save_path

        return vals, None

    # ─── Calculate ────────────────────────────────────────────────────────────

    def _on_calculate(self):
        vals, err = self._validate()
        if err:
            self.error_label.configure(text=err)
            return
        self.error_label.configure(text="")
        self._show_progress_screen()
        self._calc_thread = threading.Thread(
            target=self._run_calc, args=(vals,), daemon=True)
        self._calc_thread.start()

    def _run_calc(self, vals):
        try:
            def progress_cb(phase_name, num, total):
                self.after(0, lambda: self._update_progress(
                    phase_name, num, total))

            result = calculate_all(
                name=vals["name"],
                birth_date=vals["birth_date"],
                birth_time=vals["birth_time"],
                timezone=vals["timezone"],
                lat=vals["latitude"],
                lon=vals["longitude"],
                city=vals["city"],
                progress_callback=progress_cb,
                dasha_levels=vals["dasha_levels"],
                transit_from=vals.get("transit_from"),
                transit_to=vals.get("transit_to"),
                tajaka_from_year=vals.get("tajaka_from_year"),
                tajaka_to_year=vals.get("tajaka_to_year"),
            )

            cfg = {
                "name": vals["name"],
                "birth_date": vals["birth_date"],
                "birth_time": vals["birth_time"],
                "timezone": vals["timezone"],
                "latitude": vals["latitude"],
                "longitude": vals["longitude"],
                "city": vals["city"],
            }

            main_md = generate_full_md(
                cfg, result,
                embed_prompt=vals.get("embed_prompt", False))

            detail_sections = []
            detail_files = []
            for dp in vals.get("detail_periods", []):
                try:
                    tz = vals["timezone"]
                    birth_jd = parse_time_to_utc(
                        vals["birth_date"], vals["birth_time"], tz)
                    moon_lon = result["natal"]["planets"]["Moon"][
                        "NirayanaLongitude"]

                    ds_jd = parse_time_to_utc(dp["from"], "00:00", tz)
                    de_jd = parse_time_to_utc(dp["to"], "23:59", tz)

                    detail_tl = vimshottari_timeline(
                        birth_jd, moon_lon, levels=dp["depth"],
                        detail_start_jd=ds_jd, detail_end_jd=de_jd,
                    )

                    detail_range = {"start": dp["from"], "end": dp["to"]}

                    if vals.get("append_to_main"):
                        from app.export import _generate_dasha_md
                        dasa_data = {
                            "full_timeline": detail_tl,
                            "levels": dp["depth"],
                            "detail_range": detail_range,
                        }
                        section_lines = _generate_dasha_md(dasa_data)
                        if section_lines:
                            detail_sections.append("\n".join(section_lines))
                    else:
                        detail_md = generate_dasha_detail_md(
                            cfg, detail_tl, detail_range, dp["depth"],
                            embed_prompt=vals.get("embed_prompt_detail",
                                                  False),
                        )
                        detail_files.append((dp, detail_md))
                except Exception:
                    pass

            if detail_sections:
                main_md += "\n\n---\n\n# Detail Period Analysis\n"
                main_md += "\n".join(detail_sections)

            save_dir = Path(vals["save_path"])
            save_dir.mkdir(parents=True, exist_ok=True)

            safe_name = re.sub(
                r"[^\w\s-]", "", vals["name"]).strip().replace(" ", "_")
            paths = []

            main_path = save_dir / f"{safe_name}_Vedic_Astrology.md"
            if main_path.exists():
                try:
                    main_path.unlink()
                except OSError:
                    pass
            main_path.write_text(main_md, encoding="utf-8")
            paths.append(main_path)

            if vals.get("save_prompt_separate"):
                prompt_path = save_prompt_file(save_dir)
                if prompt_path:
                    paths.append(prompt_path)

            for dp, content in detail_files:
                df = dp["from"].replace("/", "")
                dt = dp["to"].replace("/", "")
                detail_path = save_dir / f"{safe_name}_Dasha_{df}_{dt}.md"
                if detail_path.exists():
                    try:
                        detail_path.unlink()
                    except OSError:
                        pass
                detail_path.write_text(content, encoding="utf-8")
                paths.append(detail_path)

            self.after(0, lambda: self._show_result_screen(paths))

        except Exception as exc:
            err_msg = str(exc)
            self.after(0, lambda: self._show_error_screen(err_msg))

    # ─── Progress Screen ──────────────────────────────────────────────────────

    def _show_progress_screen(self):
        for w in self.container.winfo_children():
            w.destroy()

        center = ctk.CTkFrame(self.container, fg_color="transparent")
        center.place(relx=0.5, rely=0.45, anchor="center")

        ctk.CTkLabel(
            center, text="Вычисление...",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(pady=(0, 20))

        self.progress_bar = ctk.CTkProgressBar(
            center, width=400, progress_color=COL_ACCENT)
        self.progress_bar.pack(pady=10)
        self.progress_bar.set(0)

        self.progress_label = ctk.CTkLabel(
            center, text="Запуск...",
            font=ctk.CTkFont(size=13), text_color=COL_MUTED,
        )
        self.progress_label.pack(pady=10)

    def _update_progress(self, phase_name, num, total):
        if hasattr(self, "progress_bar"):
            self.progress_bar.set(num / total)
            self.progress_label.configure(text=phase_name)

    # ─── Result Screen ────────────────────────────────────────────────────────

    def _show_result_screen(self, paths):
        for w in self.container.winfo_children():
            w.destroy()
        self._output_paths = paths

        center = ctk.CTkFrame(self.container, fg_color="transparent")
        center.place(relx=0.5, rely=0.4, anchor="center")

        ctk.CTkLabel(
            center, text="✓  Расчёты завершены",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=COL_SUCCESS,
        ).pack(pady=(0, 16))

        save_dir = paths[0].parent if paths else DOWNLOADS
        ctk.CTkLabel(
            center, text=f"Сохранено: {save_dir}",
            font=ctk.CTkFont(size=13), text_color=COL_MUTED,
        ).pack(pady=(0, 12))

        file_frame = ctk.CTkFrame(center, corner_radius=10)
        file_frame.pack(padx=20, pady=8)
        for p in paths:
            ctk.CTkLabel(
                file_frame, text=f"  📄  {p.name}",
                font=ctk.CTkFont(size=13), anchor="w",
            ).pack(padx=18, pady=5, anchor="w")

        btn_frame = ctk.CTkFrame(center, fg_color="transparent")
        btn_frame.pack(pady=24)

        ctk.CTkButton(
            btn_frame, text="Открыть в Finder", width=180, height=42,
            corner_radius=10,
            fg_color=COL_ACCENT, hover_color=COL_ACCENT_HOVER,
            text_color="#1a1a1a",
            command=self._open_finder,
        ).pack(side="left", padx=10)

        ctk.CTkButton(
            btn_frame, text="Новый расчёт", width=180, height=42,
            corner_radius=10,
            fg_color="gray35", hover_color="gray45",
            command=self._build_input_screen,
        ).pack(side="left", padx=10)

    def _open_finder(self):
        if self._output_paths:
            subprocess.run(["open", "-R", str(self._output_paths[0])])

    # ─── Error Screen ─────────────────────────────────────────────────────────

    def _show_error_screen(self, error_msg):
        for w in self.container.winfo_children():
            w.destroy()

        center = ctk.CTkFrame(self.container, fg_color="transparent")
        center.place(relx=0.5, rely=0.4, anchor="center")

        ctk.CTkLabel(
            center, text="Ошибка",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=COL_ERROR,
        ).pack(pady=(0, 12))

        ctk.CTkLabel(
            center, text=error_msg,
            font=ctk.CTkFont(size=13), text_color=COL_MUTED,
            wraplength=500,
        ).pack(pady=10, padx=20)

        ctk.CTkButton(
            center, text="Назад", width=160, height=42,
            corner_radius=10,
            command=self._build_input_screen,
        ).pack(pady=24)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
