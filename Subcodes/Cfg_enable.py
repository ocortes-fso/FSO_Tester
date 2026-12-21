"""
CFG_ENABLE: the parameter lock owned by the CFG_Script on the flight controller.

While CFG_ENABLE is 1 the script does not let other parameters be changed, so
the body test has to put it to 0 before writing anything and back to 1 once it
has finished - however it finishes.

A board without the script does not have the parameter at all. That is a
warning, not a failure: there is no lock, so the tests can still run.
"""

import os
import sys
import time

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from Subcodes import Mav_util

NAME = "CFG_ENABLE"
# ArduPilot may simply not answer when asked for a parameter it does not have,
# which looks the same as a dead link. So when CFG_ENABLE does not answer, ask
# for one that every board has: if THAT answers, CFG_ENABLE is really missing.
CONTROL_NAME = "BATT8_MONITOR"

READ_ATTEMPTS = 3
LOCK_WINDOW_S = 45.0            # keep trying to re-lock for this long
LOCK_RETRY_S = 2.0

# What unlock() found
UNLOCKED = "unlocked"           # it exists and is confirmed at 0
MISSING = "missing"             # the CFG_Script is not on this board
REFUSED = "refused"             # it exists but would not go to 0
NO_REPLY = "no reply"           # the FC is not answering parameter requests


def _read(master, name):
    for _ in range(READ_ATTEMPTS):
        value = Mav_util.read_param(master, name)
        if value is not None:
            return value
    return None


def unlock():
    """Look for CFG_ENABLE and put it to 0. Returns one of the states above."""
    master = Mav_util.connect(tag="CFG")
    if master is None:
        return NO_REPLY
    try:
        value = _read(master, NAME)
        if value is None:
            if _read(master, CONTROL_NAME) is None:
                print("[CFG] the FC is not answering parameter requests")
                return NO_REPLY
            print(f"[CFG] WARNING: {NAME} not found - CFG_Script not present")
            return MISSING

        print(f"[CFG] {NAME} = {value:g}, setting it to 0")
        if Mav_util.set_params(master, {NAME: 0}, tag="CFG"):
            return REFUSED
        return UNLOCKED
    finally:
        Mav_util.close(master)


def lock():
    """
    Put CFG_ENABLE back to 1. Returns True only if it was read back as 1.

    Keeps retrying for LOCK_WINDOW_S, because this can run right after a test
    failed half way through a reboot, with the link still down.
    """
    deadline = time.time() + LOCK_WINDOW_S
    while True:
        master = None
        try:
            master = Mav_util.connect(tag="CFG")
            if master is not None and not Mav_util.set_params(
                    master, {NAME: 1}, tag="CFG", rounds=1):
                print(f"[CFG] {NAME} = 1 confirmed")
                return True
        except Exception as e:
            print(f"[CFG] lock: {e}")
        finally:
            Mav_util.close(master)

        if time.time() >= deadline:
            print(f"[CFG] FAILED to set {NAME} back to 1")
            return False
        time.sleep(LOCK_RETRY_S)
