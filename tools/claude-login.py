#!/usr/bin/env python3
"""Runs `claude setup-token` in a terminal of its own. The address goes to <dir>/url, the code is read from
<dir>/code, and the token goes straight to servitor-secret: it is never printed. Run as root."""
import os, pty, re, struct, fcntl, termios, select, subprocess, sys, time
d = sys.argv[1]; os.makedirs(d, mode=0o700, exist_ok=True)
for f in ("url", "code", "etat"):
    if os.path.exists(f"{d}/{f}"): os.remove(f"{d}/{f}")
def state(s): open(f"{d}/etat", "w").write(s + "\n")
env = {"PATH": "/opt/servitor/claude/current:/usr/bin:/bin", "HOME": d, "TERM": "xterm-256color", "BROWSER": "true"}
pid, fd = pty.fork()
if pid == 0: os.execvpe("claude", ["claude", "setup-token"], env)
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 2000, 0, 0))
buf = ""; end = time.time() + 3600; sent = False
clean = lambda s: re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b.", "", s)
while time.time() < end:
    if select.select([fd], [], [], 1)[0]:
        try: buf += os.read(fd, 65536).decode("utf8", "replace")
        except OSError: break
    text = clean(buf)
    m = re.search(r"https://\S*oauth\S*", text)
    if m and not os.path.exists(f"{d}/url"): open(f"{d}/url", "w").write(m[0]); state("attend le code")
    if not sent and os.path.exists(f"{d}/code"):
        code = open(f"{d}/code").read().strip(); os.remove(f"{d}/code"); buf = ""
        os.write(fd, code.encode()); time.sleep(1); os.write(fd, b"\r"); sent = True; state("code envoyé")
    t = re.search(r"sk-ant-oat[A-Za-z0-9_-]{60,}", text)
    if sent and t:
        r = subprocess.run(["/usr/local/sbin/servitor-secret", "claude_token"], input=t[0], text=True); state("rangé" if r.returncode == 0 else "échec du rangement"); sys.exit(r.returncode)
state("échec : " + re.sub(r"sk-ant\S+", "[jeton]", clean(buf))[-400:]); sys.exit(1)
