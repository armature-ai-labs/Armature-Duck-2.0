"""Copy the system log of this startup to the card in real time, every second fsync(Armbian of /var/log In the memory, it will be lost when the power is unplugged.).
Skip robotd Every time when starting 20 ms One piece IMU settling Refresh the screen. Usage: python3 duck_journal.py Output file"""
import os, subprocess, sys, threading, time
out = sys.argv[1]
p = subprocess.Popen(['journalctl', '-b', '-f', '-n', 'all', '-o', 'short-precise', '--no-pager'],
                     stdout=subprocess.PIPE, text=True, errors='replace')
f = open(out, 'a'); lock = threading.Lock()
def syncer():
    while True:
        time.sleep(1)
        with lock:
            f.flush(); os.fsync(f.fileno())
threading.Thread(target=syncer, daemon=True).start()
for line in p.stdout:
    if 'settling' in line:
        continue
    with lock:
        f.write(line)
