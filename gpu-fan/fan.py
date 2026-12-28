"""Graphics card fan curve. The driver's own curve reacts late: an AI job heats the card by 20 degrees in seconds.
Any error, and every normal stop, gives the fans back to the driver."""
import ctypes
import pathlib
import signal
import sys
import time

CURVE = ((50, 40), (60, 65), (70, 85), (75, 100))  # (degrees C, fan %), straight lines in between
STEP_DOWN = 2   # % per round, so the fans do not hunt up and down
SECONDS = 2
ALIVE = pathlib.Path("/tmp/alive")  # read by the health check


def speed_for(temp):
    if temp <= CURVE[0][0]:
        return CURVE[0][1]
    for (t1, s1), (t2, s2) in zip(CURVE, CURVE[1:]):
        if temp <= t2:
            return round(s1 + (s2 - s1) * (temp - t1) / (t2 - t1))
    return CURVE[-1][1]


def next_speed(current, temp):
    """Up at once, down slowly."""
    return max(speed_for(temp), current - STEP_DOWN)


def main():
    nvml = ctypes.CDLL("libnvidia-ml.so.1")
    nvml.nvmlErrorString.restype = ctypes.c_char_p

    def call(name, *args):
        code = getattr(nvml, name)(*args)
        if code:
            raise RuntimeError(f"{name}: {nvml.nvmlErrorString(code).decode()}")

    call("nvmlInit_v2")
    card, fans, temp = ctypes.c_void_p(), ctypes.c_uint(), ctypes.c_uint()
    call("nvmlDeviceGetHandleByIndex_v2", 0, ctypes.byref(card))
    call("nvmlDeviceGetNumFans", card, ctypes.byref(fans))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    current, logged = 0, None
    try:
        while True:
            call("nvmlDeviceGetTemperature", card, 0, ctypes.byref(temp))
            wanted = next_speed(current, temp.value)
            if wanted != current:
                for i in range(fans.value):
                    call("nvmlDeviceSetFanSpeed_v2", card, i, wanted)
                current = wanted
            if logged is None or abs(current - logged) >= 20:
                print(f"{temp.value} C, fans {current} %", flush=True)
                logged = current
            ALIVE.touch()
            time.sleep(SECONDS)
    finally:
        for i in range(fans.value):
            nvml.nvmlDeviceSetDefaultFanSpeed_v2(card, i)
        print("fans are automatic again", flush=True)


if __name__ == "__main__":
    main()
