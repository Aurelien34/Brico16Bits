#!/usr/bin/env python3
# Sends a ROM to the BricoNeo Data port; --storebank N then sends
# "storebank N" to its Console port. Needs pyserial.
import argparse, os, re, subprocess as sp, sys
from functools import lru_cache
try:
  import serial
  from serial.tools.list_ports import comports
except ImportError:
  sys.exit("pyserial missing: python3 -m pip install pyserial\nor: python3 -m venv v && "
           "v/bin/pip install pyserial; then use v/bin/python")

RULE = ("""echo 'SUBSYSTEM=="tty", ATTRS{idVendor}=="cafe", ATTRS{idProduct}=="4002", """
        """TAG+="uaccess", ENV{ID_MM_DEVICE_IGNORE}="1"' | sudo tee /etc/udev/rules.d/99-briconeo.rules\n"""
        "sudo udevadm control --reload-rules && sudo udevadm trigger  # then replug")

def warn(m):
  print("warning: " + m, file=sys.stderr)

@lru_cache(None)
def win_names():
  # usbser hides interface names
  ps = ("Get-PnpDevice -Class Ports -PresentOnly | % { $p = $_ | Get-PnpDeviceProperty "
        "DEVPKEY_Device_BusReportedDeviceDesc; \"$($_.FriendlyName)`t$($p.Data)\" }")
  try:
    out = sp.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=30).stdout
  except (OSError, sp.TimeoutExpired):
    return {}
  return {m[1]: m[2].strip() for m in re.finditer(r"\((COM\d+)\)[^\t\n]*\t(.*)", out.decode(errors="replace"))}

def find(name, itf):
  ports = comports()
  if sys.platform == "darwin":
    # pyserial mixes up the names; ports end in bInterfaceNumber + 1
    m = [p.device for p in ports if (p.vid, p.pid) == (0xCAFE, 0x4002) and p.device.endswith(str(itf + 1))]
  else:
    m = [p.device for p in ports if name in (p.description or "")]
    if not m and os.name == "nt":
      m = [p.device for p in ports if name in win_names().get(p.device, "")]
  if len(m) != 1:
    sys.exit(f"{len(m)} ports match {name!r} (seen: {', '.join(p.device for p in ports) or 'none'}). "
             "Plug the BricoNeo in or use --data-port/--console-port")
  return m[0]

def check(port):
  if sys.platform.startswith("linux"):
    if not os.access(port, os.R_OK | os.W_OK):
      import grp, pwd
      g = grp.getgrgid(os.stat(port).st_gid).gr_name
      u = pwd.getpwuid(os.getuid()).pw_name
      sys.exit(f"No access to {port}: " + (
        f"you are in group {g}, log out and back in" if u in grp.getgrnam(g).gr_mem else
        f"run 'sudo usermod -aG {g} {u}' then log out and back in, or add this udev rule:\n{RULE}"))
    try:
      mm = sp.run(["systemctl", "-q", "is-active", "ModemManager"], timeout=5).returncode == 0
      if mm and "ID_MM_DEVICE_IGNORE=1" not in sp.run(["udevadm", "info", "-q", "property", "-n", port],
        capture_output=True, text=True, timeout=5).stdout:
        warn(f"ModemManager may write to {port}. To prevent it:\n{RULE}")
    except (OSError, sp.TimeoutExpired):
      pass
  elif port.startswith("/dev/tty."):
    warn(f"on macOS, use /dev/cu.{port[9:]}")

def send(port, data, ack=False):
  try:
    with serial.Serial(port, 115200, timeout=2, write_timeout=10) as s:
      s.write(data)
      s.flush()
      # ROM: OK/ERROR reply
      r = ack and s.readline().decode(errors="replace").strip()
  except serial.SerialException as e:
    sys.exit(f"{port}: {e}\nBricoNeo unplugged, or port open in another program?")
  print(f"Sent {len(data)} bytes to {port}" + (f", BricoNeo: {r}" if r else ""))
  return r

a = argparse.ArgumentParser()
a.add_argument("rom")
a.add_argument("--data-port")
a.add_argument("--console-port")
a.add_argument("--storebank", type=int, help="then storebank N on the Console port")
a = a.parse_args()
try:
  data = open(a.rom, "rb").read()
except OSError as e:
  sys.exit(e)
dp = a.data_port or find("BricoNeo Data", 2)
cp = a.storebank is not None and (a.console_port or find("BricoNeo Console", 0))
for p in filter(None, (dp, cp)):
  check(p)
r = send(dp, data, True)
if r.startswith("ERROR"):
  sys.exit(1)
if not r:
  warn("no reply from the BricoNeo (old firmware?)")
  if cp:  # it could store a ROM not finalized yet
    sys.exit("storebank not sent")
if cp:
  send(cp, f"storebank {a.storebank}\n".encode())
