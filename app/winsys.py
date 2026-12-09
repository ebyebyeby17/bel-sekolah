"""Fungsi khusus Windows: auto-start, satu instance, cegah sleep, shutdown/restart,
dan jadwal bangun (wake timer) lewat Task Scheduler. Di OS lain fungsi menjadi 'dry run'."""
import ctypes
import logging
import os
import subprocess
import sys
import tempfile

from . import config

log = logging.getLogger(__name__)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
WAKE_TASK = r"BelSekolah\BangunkanPC"
NO_WINDOW = 0x08000000


def _run(args):
    """Jalankan perintah Windows tanpa memunculkan jendela hitam."""
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=30,
                           creationflags=NO_WINDOW if config.IS_WINDOWS else 0)
        out = (p.stdout or "") + (p.stderr or "")
        return p.returncode == 0, out.strip()
    except Exception as e:
        return False, str(e)


def launch_command():
    """Perintah untuk menjalankan aplikasi ini (dipakai auto-start & tugas bangun)."""
    if getattr(sys, "frozen", False):
        return sys.executable, ""
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    main = os.path.join(config.BASE_DIR, "main.py")
    return exe, f'"{main}"'


# ---------------------------------------------------------------- DPI & satu instance
def enable_dpi_awareness():
    if not config.IS_WINDOWS:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_mutex = None


def acquire_single_instance():
    """False jika aplikasi sudah berjalan (mencegah dua bel berbunyi bersamaan)."""
    global _mutex
    if not config.IS_WINDOWS:
        return True
    _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\" + config.APP_ID)
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


# ---------------------------------------------------------------- auto-start
def set_autostart(enable):
    if not config.IS_WINDOWS:
        log.info("[dry-run] autostart=%s", enable)
        return True
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enable:
                exe, args = launch_command()
                winreg.SetValueEx(k, config.APP_ID, 0, winreg.REG_SZ, f'"{exe}" {args}'.strip())
            else:
                try:
                    winreg.DeleteValue(k, config.APP_ID)
                except FileNotFoundError:
                    pass
        return True
    except OSError as e:
        log.error("Gagal mengatur auto-start: %s", e)
        return False


def is_autostart_enabled():
    if not config.IS_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, config.APP_ID)
            return True
    except OSError:
        return False


# ---------------------------------------------------------------- cegah sleep
def keep_awake(enable):
    if not config.IS_WINDOWS:
        return
    ES_CONTINUOUS, ES_SYSTEM, ES_DISPLAY = 0x80000000, 0x00000001, 0x00000002
    flags = ES_CONTINUOUS | (ES_SYSTEM | ES_DISPLAY if enable else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flags)


# ---------------------------------------------------------------- aksi daya
ACTION_LABEL = {"shutdown": "Matikan (Shutdown)", "restart": "Mulai ulang (Restart)",
                "sleep": "Tidur (Sleep)", "hibernate": "Hibernasi"}


def power_action(action):
    log.warning("Menjalankan aksi daya: %s", action)
    if not config.IS_WINDOWS:
        log.info("[dry-run] %s", action)
        return True, "dry-run"
    if action == "shutdown":
        return _run(["shutdown", "/s", "/f", "/t", "0"])
    if action == "restart":
        return _run(["shutdown", "/r", "/f", "/t", "0"])
    if action in ("sleep", "hibernate"):
        ok = ctypes.windll.powrprof.SetSuspendState(action == "hibernate", True, False)
        return bool(ok), ""
    return False, "aksi tidak dikenal"


# ---------------------------------------------------------------- jadwal bangun (Auto-ON)
_DAY_TAGS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def build_wake_task_xml(hhmm, days_mask):
    exe, args = launch_command()
    days = "".join(f"<{_DAY_TAGS[i]} />" for i, c in enumerate(days_mask) if c == "1") or "<Monday />"
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Membangunkan PC dari Sleep/Hibernate untuk {esc(config.APP_NAME)}</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>2024-01-01T{hhmm}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByWeek><WeeksInterval>1</WeeksInterval><DaysOfWeek>{days}</DaysOfWeek></ScheduleByWeek>
    </CalendarTrigger>
  </Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <WakeToRun>true</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author"><Exec><Command>{esc(exe)}</Command><Arguments>{esc(args)}</Arguments></Exec></Actions>
</Task>
"""


def create_wake_task(hhmm, days_mask):
    xml = build_wake_task_xml(hhmm, days_mask)
    if not config.IS_WINDOWS:
        return True, "[dry-run] XML dibuat:\n" + xml
    path = os.path.join(tempfile.gettempdir(), "belsekolah_wake.xml")
    with open(path, "w", encoding="utf-16") as f:
        f.write(xml)
    ok, out = _run(["schtasks", "/create", "/tn", WAKE_TASK, "/xml", path, "/f"])
    try:
        os.remove(path)
    except OSError:
        pass
    return ok, out


def delete_wake_task():
    if not config.IS_WINDOWS:
        return True, "[dry-run]"
    return _run(["schtasks", "/delete", "/tn", WAKE_TASK, "/f"])


def query_wake_task():
    if not config.IS_WINDOWS:
        return False, "[dry-run]"
    return _run(["schtasks", "/query", "/tn", WAKE_TASK, "/v", "/fo", "list"])


def allow_wake_timers():
    """Aktifkan 'Allow wake timers' di power plan aktif (AC & baterai)."""
    if not config.IS_WINDOWS:
        return True, "[dry-run]"
    outs = []
    ok_all = True
    for args in (["powercfg", "/setacvalueindex", "SCHEME_CURRENT", "SUB_SLEEP", "RTCWAKE", "1"],
                 ["powercfg", "/setdcvalueindex", "SCHEME_CURRENT", "SUB_SLEEP", "RTCWAKE", "1"],
                 ["powercfg", "/setactive", "SCHEME_CURRENT"]):
        ok, out = _run(args)
        ok_all &= ok
        if out:
            outs.append(out)
    return ok_all, "\n".join(outs) or "Wake timer diizinkan pada power plan aktif."


def list_wake_timers():
    if not config.IS_WINDOWS:
        return True, "[dry-run]"
    return _run(["powercfg", "/waketimers"])
