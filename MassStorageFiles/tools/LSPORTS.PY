#!/usr/bin/env python3
# Lists the BricoNeo serial ports and their role. Needs pyserial.
import os, re, subprocess as sp, sys
try:
  from serial.tools.list_ports import comports
except ImportError:
  sys.exit("pyserial missing: python3 -m pip install pyserial")

RULE = ("""echo 'SUBSYSTEM=="tty", ATTRS{idVendor}=="cafe", ATTRS{idProduct}=="4002", """
        """TAG+="uaccess", ENV{ID_MM_DEVICE_IGNORE}="1"' | sudo tee /etc/udev/rules.d/99-briconeo.rules\n"""
        "sudo udevadm control --reload-rules && sudo udevadm trigger  # then replug")
# bInterfaceNumber: role
ROLES = {0: "Console  commands, terminal", 2: "Data     ROM upload (sendrom.py)"}
# usbser hides interface names
win = os.name == "nt" and sp.run(["powershell", "-NoProfile", "-Command", "Get-PnpDevice -Class Ports -PresentOnly"
  "|%{\"$($_.FriendlyName)`t$(($_|Get-PnpDeviceProperty DEVPKEY_Device_BusReportedDeviceDesc).Data)\"}"],
  capture_output=True, text=True, errors="replace").stdout

def itf(p):
  if sys.platform == "darwin":
    # pyserial mixes up the names; ports end in bInterfaceNumber + 1
    return int(p.device[-1]) - 1
  n = p.description
  if win:
    n = (re.findall(rf"\({p.device}\)[^\t\n]*\t(.*)", win) or [n])[0]
  for i, r in ROLES.items():
    if "BricoNeo " + r.split()[0] in n:
      return i

def check(port):
  if sys.platform != "linux":
    return
  if not os.access(port, os.R_OK | os.W_OK):
    import grp, pwd
    g = grp.getgrgid(os.stat(port).st_gid).gr_name
    u = pwd.getpwuid(os.getuid()).pw_name
    return (f"No access to {port}: " + (
      f"you are in group {g}, log out and back in" if u in grp.getgrnam(g).gr_mem else
      f"run 'sudo usermod -aG {g} {u}' then log out and back in, or add this udev rule:\n{RULE}"))
  try:
    if sp.run(["systemctl", "-q", "is-active", "ModemManager"]).returncode == 0 and "ID_MM_DEVICE_IGNORE=1" \
       not in sp.run(["udevadm", "info", "-q", "property", "-n", port], capture_output=True, text=True).stdout:
      return f"ModemManager may write to {port}. To prevent it:\n{RULE}"
  except OSError:
    pass

ports = comports()
found = sorted(((p.serial_number or "", itf(p), p.device) for p in ports if (p.vid, p.pid) == (0xCAFE, 0x4002)),
               key=str)
if not found:
  sys.exit(f"No BricoNeo found (seen: {', '.join(p.device for p in ports) or 'none'})")
w = max(len(d) for _, _, d in found)
for s, i, d in found:
  print(f"{d:<{w}}  {ROLES.get(i, "?"):<32}  BricoNeo {s}")
for m in {check(d) for _, _, d in found} - {None}:
  print("warning: " + m, file=sys.stderr)
