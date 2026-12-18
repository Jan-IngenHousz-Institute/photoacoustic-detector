"""hwtest.py PORT OUT.json - hardware check of the ActoPulser test build, light off throughout.

    python hwtest.py COM10 data/261217/03_hwtest.json

Sends id, status, 'set current 0' (a DAC write and read-back at 0 mA), selftest, i2ctest
(firmware 1.0.5: SDA/SCL line test and address scans) and dump, prints a summary and saves
every reply. Never switches the light on, so it says nothing about the LED channels."""
import json, sys, time
import serial

port, out = sys.argv[1], sys.argv[2]
s = serial.Serial(port, 115200, timeout=0.1)
rx = b""
res = {"port": port, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "replies": {}, "logs": [], "data": []}

def pump(dur, want=None):
    global rx
    got = None
    t_end = time.time() + dur
    while time.time() < t_end:
        rx += s.read(65536)
        while b"\n" in rx:
            line, rx = rx.split(b"\n", 1)
            line = line.strip()
            if not line.startswith(b"{"):
                continue
            try:
                m = json.loads(line)
            except ValueError:
                continue
            t = m.get("type")
            if t == "burst":
                continue
            if t == "data":
                res["data"].append({k: m.get(k) for k in ("seq", "rms_db", "amp_db", "peak", "clk", "dc", "ovl", "light")})
            elif t == "log":
                res["logs"].append(m)
            elif want and t in want and got is None:
                got = m
        if got is not None and want:
            return got
    return got

def ask(cmd, want, dur=2.0):
    s.write((cmd + "\n").encode())
    m = pump(dur, want)
    res["replies"][cmd] = m
    return m

pump(0.5)
ask("light off", ("ack", "error"))
ask("id", ("id",))
ask("status", ("status",))
ask("set current 0", ("ack", "error"))
ask("selftest", ("selftest",), 4.0)
ask("i2ctest", ("i2ctest", "error"), 4.0)
ask("dump", ("regs", "error"), 3.0)
pump(4.0)                      # logs of the once-a-second ADC search, a few data blocks
ask("status", ("status",))
res["replies"]["status_end"] = res["replies"].pop("status")
ask("light off", ("ack", "error"))
s.close()
res["data"] = res["data"][-10:]
json.dump(res, open(out, "w"), indent=1)

r = res["replies"]
print("id:", json.dumps(r["id"]))
print("set current 0:", json.dumps(r["set current 0"]))
print("selftest:")
for e in (r["selftest"] or {}).get("results", []):
    print("  %-20s %-5s %s" % (e["name"], e["status"], e["detail"]))
t = r.get("i2ctest") or {}
if t.get("type") == "i2ctest":
    ok_lines = (t["idle_pulldown"] == {"sda": 1, "scl": 1} and t["scl_low"] == {"scl": 0, "sda": 1}
                and t["sda_low"] == {"sda": 0, "scl": 1})
    print("i2ctest:")
    print("  lines      %s  idle %s, SCL low %s, SDA low %s, rise polls sda %d scl %d" % (
        "pass" if ok_lines else "FAIL", t["idle_pulldown"], t["scl_low"], t["sda_low"],
        t["rise"]["sda_polls"], t["rise"]["scl_polls"]))
    print("  bit-banged scan      answers at", t["bitbang"]["found"], "| SCL hung", t["bitbang"]["scl_hung"],
          "| SDA conflicts", t["bitbang"]["sda_conflicts"])
    for k in ("scan_400k", "scan_100k"):
        print("  peripheral %s  answers at" % k, t[k]["found"], "| timeouts", t[k]["timeouts"])
    print("  LDAC", t["ldac"], "| PULSE a..d", t["pulse_pins"])
else:
    print("i2ctest:", json.dumps(t))
print("dump: %d ADC registers" % len((r["dump"] or {}).get("regs", {})))
print("status_end:", json.dumps(r["status_end"]))
print("logs:")
for l in res["logs"][-12:]:
    print("  ", json.dumps(l))
print("last data:", json.dumps(res["data"][-3:]))
