"""4.45.2 repro: programs the Linux download starts (systemctl) got the
download's own library folder, so systemctl on a Raspberry Pi loaded an older
libcrypto and failed. Prints BUG, or OK with --fixed. No real programs run."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from eaveluxos import autostart

MEI = "/tmp/_MEIDaipmW"
env = {"LD_LIBRARY_PATH": MEI, "LD_LIBRARY_PATH_ORIG": "/opt/vc/lib", "PATH": "/usr/bin"}
if "--fixed" in sys.argv:
    autostart.system_libraries(env, meipass=MEI)
given_to_systemctl = env.get("LD_LIBRARY_PATH", "")
if MEI in given_to_systemctl.split(":"):
    print("BUG: systemctl would load the download's libraries from", given_to_systemctl)
else:
    print("OK: systemctl gets", repr(given_to_systemctl))
