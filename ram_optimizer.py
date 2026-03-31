"""
RamCleaner - Windows RAM Optimizer
Frees RAM by trimming process working sets via Windows API
"""
import tkinter as tk
from tkinter import ttk, messagebox
import psutil
import ctypes
import ctypes.wintypes
import threading
import time
import sys
import os

# ── Windows API setup ──────────────────────────────────────────────────────────
kernel32 = ctypes.windll.kernel32
psapi    = ctypes.windll.psapi

PROCESS_ALL_ACCESS          = 0x1F0FFF
PROCESS_QUERY_INFORMATION   = 0x0400
PROCESS_SET_QUOTA           = 0x0100

def get_ram_info():
    vm = psutil.virtual_memory()
    return {
        "total":     vm.total,
        "used":      vm.used,
        "available": vm.available,
        "percent":   vm.percent,
    }

def bytes_to_mb(b):
    return b / (1024 ** 2)

def bytes_to_gb(b):
    return b / (1024 ** 3)

def fmt_mb(b):
    mb = bytes_to_mb(b)
    if mb >= 1024:
        return f"{mb/1024:.2f} GB"
    return f"{mb:.0f} MB"

def trim_working_sets():
    """
    Iterates all accessible processes and calls SetProcessWorkingSetSize(-1,-1)
    which forces Windows to trim each process's working set to minimum.
    Requires SeDebugPrivilege or at least matching-user rights.
    """
    freed = 0
    before = psutil.virtual_memory().available

    for proc in psutil.process_iter(['pid', 'name']):
        try:
            pid = proc.info['pid']
            if pid == 0:
                continue
            handle = kernel32.OpenProcess(
                PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA,
                False, pid
            )
            if handle:
                kernel32.SetProcessWorkingSetSize(handle, ctypes.c_size_t(-1), ctypes.c_size_t(-1))
                kernel32.CloseHandle(handle)
        except Exception:
            pass

    time.sleep(0.5)
    after = psutil.virtual_memory().available
    freed = max(0, after - before)
    return freed

def get_processes():
    procs = []
    for p in psutil.process_iter(['pid', 'name', 'memory_info', 'status', 'username']):
        try:
            mi = p.info['memory_info']
            if mi:
                procs.append({
                    'pid':    p.info['pid'],
                    'name':   p.info['name'],
                    'rss':    mi.rss,
                    'status': p.info['status'],
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    procs.sort(key=lambda x: x['rss'], reverse=True)
    return procs[:60]

def kill_process(pid):
    try:
        p = psutil.Process(pid)
        p.terminate()
        return True
    except Exception as e:
        return False

# ── Colour palette ─────────────────────────────────────────────────────────────
BG          = "#0D0F14"
PANEL       = "#13161E"
CARD        = "#191C27"
BORDER      = "#252A3A"
ACCENT      = "#00E5FF"
ACCENT2     = "#7C3AED"
TEXT        = "#E8EAF0"
MUTED       = "#6B7280"
RED         = "#FF4757"
GREEN       = "#00E096"
YELLOW      = "#FFD60A"

# ── Main App ───────────────────────────────────────────────────────────────────
class RamCleanerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("RamCleaner — Windows RAM Optimizer")
        self.geometry("900x640")
        self.minsize(800, 580)
        self.configure(bg=BG)
        self.resizable(True, True)

        # State
        self._optimizing = False
        self._last_freed = 0
        self._update_job = None

        # Try to enable dark title bar (Windows 10+)
        try:
            self.update()
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE,
                ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int))
        except Exception:
            pass

        self._build_ui()
        self._schedule_update()

    # ── UI Construction ────────────────────────────────────────────────────────
    def _build_ui(self):
        # ── Header bar ──
        header = tk.Frame(self, bg=PANEL, height=64)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        tk.Label(header, text="⚡", font=("Segoe UI Emoji", 22),
                 bg=PANEL, fg=ACCENT).pack(side="left", padx=(20,6), pady=10)
        tk.Label(header, text="RamCleaner", font=("Segoe UI", 18, "bold"),
                 bg=PANEL, fg=TEXT).pack(side="left", pady=10)
        tk.Label(header, text="Windows RAM Optimizer", font=("Segoe UI", 9),
                 bg=PANEL, fg=MUTED).pack(side="left", padx=(8,0), pady=(18,0))

        # live clock label
        self._clock_var = tk.StringVar(value="")
        tk.Label(header, textvariable=self._clock_var, font=("Consolas", 9),
                 bg=PANEL, fg=MUTED).pack(side="right", padx=20)

        # ── Main body ──
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=(12,0))

        # LEFT column: stats + action
        left = tk.Frame(body, bg=BG, width=270)
        left.pack(side="left", fill="y", padx=(0,12))
        left.pack_propagate(False)

        self._build_ram_card(left)
        self._build_optimize_btn(left)
        self._build_stats_card(left)

        # RIGHT column: process list
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        self._build_process_table(right)

        # Status bar
        self._status_var = tk.StringVar(value="Ready — click Optimize to free RAM")
        sb = tk.Frame(self, bg=PANEL, height=28)
        sb.pack(fill="x", side="bottom")
        sb.pack_propagate(False)
        tk.Label(sb, textvariable=self._status_var, font=("Segoe UI", 8),
                 bg=PANEL, fg=MUTED, anchor="w").pack(side="left", padx=12, fill="both", expand=True)

    def _card(self, parent, title=None):
        frame = tk.Frame(parent, bg=CARD, bd=0, highlightthickness=1,
                         highlightbackground=BORDER)
        if title:
            tk.Label(frame, text=title, font=("Segoe UI", 8, "bold"),
                     bg=CARD, fg=MUTED).pack(anchor="w", padx=14, pady=(10,0))
        return frame

    def _build_ram_card(self, parent):
        card = self._card(parent, "MEMORY USAGE")
        card.pack(fill="x", pady=(0,10))

        # Percentage label
        self._pct_var = tk.StringVar(value="—%")
        tk.Label(card, textvariable=self._pct_var,
                 font=("Segoe UI", 42, "bold"), bg=CARD, fg=ACCENT
                 ).pack(pady=(0,0))

        # Arc canvas
        self._arc_canvas = tk.Canvas(card, width=200, height=110,
                                     bg=CARD, highlightthickness=0)
        self._arc_canvas.pack()

        # Used / Free
        row = tk.Frame(card, bg=CARD)
        row.pack(pady=(0,10), fill="x", padx=14)

        self._used_var = tk.StringVar(value="— Used")
        self._free_var = tk.StringVar(value="— Free")

        for var, color, side in [(self._used_var, RED, "left"),
                                  (self._free_var, GREEN, "right")]:
            f = tk.Frame(row, bg=CARD)
            f.pack(side=side, expand=True)
            tk.Label(f, textvariable=var, font=("Segoe UI", 10, "bold"),
                     bg=CARD, fg=color).pack()

    def _draw_arc(self, pct):
        c = self._arc_canvas
        c.delete("all")
        W, H = 200, 110
        pad = 14
        x0, y0, x1, y1 = pad, pad, W-pad, H*2-pad+4

        # background arc (grey)
        c.create_arc(x0, y0, x1, y1, start=180, extent=180,
                     style="arc", outline=BORDER, width=14)

        # coloured arc
        if pct < 50:
            color = GREEN
        elif pct < 75:
            color = YELLOW
        else:
            color = RED
        c.create_arc(x0, y0, x1, y1, start=180, extent=int(180*pct/100),
                     style="arc", outline=color, width=14)

    def _build_optimize_btn(self, parent):
        self._opt_btn = tk.Button(
            parent, text="⚡  OPTIMIZE NOW",
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT2, fg="#FFFFFF", activebackground="#6D28D9",
            activeforeground="#FFFFFF",
            relief="flat", cursor="hand2", bd=0,
            padx=10, pady=12,
            command=self._start_optimize
        )
        self._opt_btn.pack(fill="x", pady=(0,10))

        self._freed_var = tk.StringVar(value="")
        tk.Label(parent, textvariable=self._freed_var,
                 font=("Segoe UI", 9), bg=BG, fg=GREEN
                 ).pack(pady=(0,4))

    def _build_stats_card(self, parent):
        card = self._card(parent, "SYSTEM INFO")
        card.pack(fill="x", pady=(0,10))

        self._info_vars = {}
        labels = [
            ("Total RAM",   "total"),
            ("Available",   "avail"),
            ("Processes",   "procs"),
            ("CPU Usage",   "cpu"),
        ]
        for lbl, key in labels:
            row = tk.Frame(card, bg=CARD)
            row.pack(fill="x", padx=14, pady=2)
            tk.Label(row, text=lbl, font=("Segoe UI", 8),
                     bg=CARD, fg=MUTED, width=12, anchor="w").pack(side="left")
            var = tk.StringVar(value="—")
            tk.Label(row, textvariable=var, font=("Consolas", 8, "bold"),
                     bg=CARD, fg=TEXT, anchor="e").pack(side="right")
            self._info_vars[key] = var

        tk.Frame(card, bg=CARD, height=8).pack()   # bottom padding

    def _build_process_table(self, parent):
        header = tk.Frame(parent, bg=PANEL)
        header.pack(fill="x")
        tk.Label(header, text="TOP PROCESSES BY MEMORY", font=("Segoe UI", 8, "bold"),
                 bg=PANEL, fg=MUTED).pack(side="left", padx=12, pady=6)
        tk.Button(header, text="↻ Refresh",
                  font=("Segoe UI", 8), bg=BORDER, fg=TEXT,
                  relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
                  command=self._refresh_procs).pack(side="right", padx=8, pady=4)

        # Treeview
        style = ttk.Style(self)
        style.theme_use("default")
        style.configure("Dark.Treeview",
                         background=CARD, foreground=TEXT,
                         fieldbackground=CARD, rowheight=26,
                         borderwidth=0, font=("Segoe UI", 8))
        style.configure("Dark.Treeview.Heading",
                         background=BORDER, foreground=MUTED,
                         relief="flat", font=("Segoe UI", 8, "bold"))
        style.map("Dark.Treeview",
                  background=[("selected", ACCENT2)],
                  foreground=[("selected", "#FFFFFF")])

        cols = ("pid", "name", "rss", "status")
        self._tree = ttk.Treeview(parent, columns=cols, show="headings",
                                   style="Dark.Treeview", selectmode="browse")
        self._tree.heading("pid",    text="PID")
        self._tree.heading("name",   text="Process Name")
        self._tree.heading("rss",    text="Memory")
        self._tree.heading("status", text="Status")
        self._tree.column("pid",    width=60,  anchor="center")
        self._tree.column("name",   width=220, anchor="w")
        self._tree.column("rss",    width=90,  anchor="e")
        self._tree.column("status", width=80,  anchor="center")

        sb = ttk.Scrollbar(parent, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True, pady=(0,0))
        sb.pack(side="right", fill="y")

        # Right-click menu
        self._ctx_menu = tk.Menu(self, tearoff=0, bg=PANEL, fg=TEXT,
                                  activebackground=ACCENT2, activeforeground="#FFF",
                                  bd=0, font=("Segoe UI", 9))
        self._ctx_menu.add_command(label="⚡ Trim Working Set", command=self._trim_selected)
        self._ctx_menu.add_command(label="💀 Kill Process",     command=self._kill_selected)
        self._tree.bind("<Button-3>", self._show_ctx)

        self._refresh_procs()

    # ── Logic ──────────────────────────────────────────────────────────────────
    def _schedule_update(self):
        self._do_update()
        self._update_job = self.after(1500, self._schedule_update)

    def _do_update(self):
        try:
            info = get_ram_info()
            pct  = info["percent"]
            self._pct_var.set(f"{pct:.0f}%")
            self._used_var.set(fmt_mb(info["used"]) + " Used")
            self._free_var.set(fmt_mb(info["available"]) + " Free")
            self._draw_arc(pct)

            self._info_vars["total"].set(fmt_mb(info["total"]))
            self._info_vars["avail"].set(fmt_mb(info["available"]))
            self._info_vars["procs"].set(str(len(list(psutil.process_iter()))))
            self._info_vars["cpu"].set(f"{psutil.cpu_percent(interval=None):.1f}%")

            now = time.strftime("%H:%M:%S")
            self._clock_var.set(f"Updated {now}")
        except Exception:
            pass

    def _refresh_procs(self):
        for row in self._tree.get_children():
            self._tree.delete(row)
        for p in get_processes():
            tag = "high" if p['rss'] > 200*1024*1024 else ("med" if p['rss'] > 50*1024*1024 else "")
            self._tree.insert("", "end",
                               values=(p['pid'], p['name'], fmt_mb(p['rss']), p['status']),
                               tags=(tag,))
        self._tree.tag_configure("high", foreground=RED)
        self._tree.tag_configure("med",  foreground=YELLOW)

    def _start_optimize(self):
        if self._optimizing:
            return
        self._optimizing = True
        self._opt_btn.config(text="⏳  Optimizing…", state="disabled", bg="#374151")
        self._freed_var.set("")
        self._status_var.set("Trimming working sets of all processes…")
        threading.Thread(target=self._run_optimize, daemon=True).start()

    def _run_optimize(self):
        freed = trim_working_sets()
        self.after(0, lambda: self._finish_optimize(freed))

    def _finish_optimize(self, freed):
        self._optimizing = False
        self._opt_btn.config(text="⚡  OPTIMIZE NOW", state="normal", bg=ACCENT2)
        if freed > 0:
            msg = f"✔ Freed {fmt_mb(freed)} of RAM"
            self._status_var.set(msg)
        else:
            msg = "✔ Working sets trimmed. OS may free pages shortly."
            self._status_var.set(msg)
        self._freed_var.set(msg)
        self._refresh_procs()
        self._do_update()

    def _show_ctx(self, event):
        row = self._tree.identify_row(event.y)
        if row:
            self._tree.selection_set(row)
            self._ctx_menu.post(event.x_root, event.y_root)

    def _trim_selected(self):
        sel = self._tree.selection()
        if not sel:
            return
        pid = int(self._tree.item(sel[0])["values"][0])
        try:
            handle = kernel32.OpenProcess(
                PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA, False, pid)
            if handle:
                kernel32.SetProcessWorkingSetSize(handle, ctypes.c_size_t(-1), ctypes.c_size_t(-1))
                kernel32.CloseHandle(handle)
                self._status_var.set(f"Trimmed working set of PID {pid}")
        except Exception as e:
            self._status_var.set(f"Could not trim PID {pid}: {e}")
        self._do_update()

    def _kill_selected(self):
        sel = self._tree.selection()
        if not sel:
            return
        pid  = int(self._tree.item(sel[0])["values"][0])
        name = self._tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Kill Process",
                               f"Terminate '{name}' (PID {pid})?\n\nUnsaved data will be lost.",
                               icon="warning"):
            ok = kill_process(pid)
            if ok:
                self._status_var.set(f"Terminated {name} (PID {pid})")
            else:
                self._status_var.set(f"Could not terminate {name} — try Run as Administrator")
            self._refresh_procs()
            self._do_update()

# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if sys.platform != "win32":
        print("RamCleaner requires Windows.")
        sys.exit(1)
    # Request elevation hint (not forced; users should run as Admin for best results)
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
    except:
        is_admin = False

    app = RamCleanerApp()

    if not is_admin:
        app.after(500, lambda: app._status_var.set(
            "⚠  Run as Administrator for maximum RAM recovery"))

    app.mainloop()
