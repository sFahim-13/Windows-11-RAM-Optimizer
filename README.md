# ⚡ RamCleaner — Windows RAM Optimizer

A lightweight Windows desktop app that **actually frees RAM** by trimming the working sets
of all running processes using the Windows `SetProcessWorkingSetSize` API.

---

## 🚀 Quick Start (Python)

1. Make sure **Python 3.8+** is installed → [python.org](https://python.org)
2. Double-click **`RamCleaner.bat`** — it installs the dependency and launches the app.

---

## 📦 Build a Standalone .EXE (no Python needed)

```
double-click  build_exe.bat
```
The compiled `RamCleaner.exe` will appear in the `dist\` folder.
Copy it anywhere — no installation required.

---

## 🔧 How it works

| Feature | What it does |
|---|---|
| **Optimize Now** | Calls `SetProcessWorkingSetSize(-1,-1)` on every process, telling Windows to swap idle pages back to the page file, freeing physical RAM |
| **Trim Working Set** | Right-click any process → trim just that one |
| **Kill Process** | Terminate any process (Administrator rights recommended) |
| **Live Stats** | RAM %, used, free, CPU usage updated every 1.5 seconds |

### ⚠ Run as Administrator
For the best results, right-click `RamCleaner.bat` and choose **Run as administrator**.
This allows trimming protected system processes for maximum RAM recovery.

---

## Requirements

- Windows 10 / 11 (32 or 64-bit)
- Python 3.8+ (only if running the `.bat` version)
- `psutil` (auto-installed by the `.bat`)

---

## ⚡ Tips

- Click **Optimize Now** when your system feels sluggish — you can typically recover 300 MB – 2 GB depending on uptime.
- The freed amount shown is the immediate change in available RAM. Windows may continue freeing pages in the background for a few seconds after optimization.
- This tool does **not** interfere with running applications; it only asks Windows to release *unused* memory pages.
