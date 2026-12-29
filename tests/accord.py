#!/usr/bin/env python3
"""À lancer en root sur une machine installée : la question sur le rapport technique, dans un vrai terminal ou sans. Remet tout comme avant, même après une erreur."""
import os, pathlib, pty, re, select, subprocess, sys, time

CONF, STATE, ASK = pathlib.Path("/etc/servitor/servitor.conf"), pathlib.Path("/var/lib/servitor-telemetry/semaine"), ["/opt/servitor/current/deploy/servitor-telemetry", "ask"]
QUESTION = "Send this report? [y/N] "


def choice(): return re.findall(r"^telemetry *= *(.*?) *$", CONF.read_text(), re.M)[-1:]
def unit(verb, name): return subprocess.run(["systemctl", verb, "-q", name]).returncode == 0
def timer(): return unit("is-active", "servitor-telemetry.timer")
def bot(): return subprocess.run(["systemctl", "show", "-p", "MainPID", "servitor-gateway"], capture_output=True, text=True).stdout


def ask(answer, before=b""):
    """Runs the question in a terminal. `answer` is typed once it is asked, None types nothing, « fin » closes the input."""
    pid, fd = pty.fork()
    if pid == 0: os.execv(ASK[0], ASK)
    if before: os.write(fd, before)
    out, typed, began = "", answer is None, time.time()
    while time.time() - began < 140:
        if not select.select([fd], [], [], 1)[0]: continue
        try: data = os.read(fd, 65536)
        except OSError: break
        if not data: break
        out += data.decode(errors="replace")
        if not typed and QUESTION in out: os.write(fd, b"\x04" if answer == "fin" else answer.encode() + b"\n"); typed = True
    assert os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == 0, out
    return out, time.time() - began


def timer_off():
    # Stopped first: to disable it also deletes its link, and a running timer without a link fails.
    for verb in ("stop", "disable"): subprocess.run(["systemctl", verb, "-q", "servitor-telemetry.timer"], stderr=subprocess.DEVNULL)
    subprocess.run(["bash", "-c", ". /opt/servitor/current/deploy/lib.sh; link_units"], check=True)


def start(line):
    text = re.sub(r"^telemetry *=.*\n", "", CONF.read_text(), flags=re.M); CONF.write_text(text + line); timer_off()


def main():
    conf, agreed = CONF.read_text(), STATE.read_bytes() if STATE.exists() else None
    enabled, active, running = unit("is-enabled", "servitor-telemetry.timer"), timer(), unit("is-active", "servitor-gateway")
    try: bad = questions()
    finally:
        # The timer last: until then nothing may read a half-restored agreement.
        timer_off(); CONF.write_text(conf)
        if agreed is None: STATE.unlink(missing_ok=True)
        else: STATE.write_bytes(agreed)
        if enabled: unit("enable", "servitor-telemetry.timer")
        if active: unit("start", "servitor-telemetry.timer")
        if running: unit("restart", "servitor-gateway")
    sys.exit(bad > 0)


def questions():
    bad = 0
    def check(name, ok):
        nonlocal bad
        bad += not ok; print("ok   " if ok else "ECHEC", name, flush=True)
    for answer, yes in (("o", 1), ("OUI", 1), ("y", 1), ("Yes", 1), ("", 0), ("n", 0), ("non", 0), ("ok", 0), ("on", 0), ("oui mais non", 0), ("fin", 0)):
        start("telemetry =\n"); pid = bot(); out, _ = ask(answer)
        check(f"« {answer} » vaut {'oui' if yes else 'non'}", "Aider à améliorer servitor ?" in out and "Help improve servitor?" in out and choice() == (["on"] if yes else ["off"]) and timer() == bool(yes) and (yes or bot() == pid))
        out, _ = ask(None); check("  et la question ne revient pas", out == "" and choice() == (["on"] if yes else ["off"]))
    start(""); ask("n"); check("un réglage absent reçoit la question aussi", choice() == ["off"])
    start("telemetry =\n"); out, _ = ask("", b"o\ny\noui"); check("ce qui est tapé avant la question ne répond pas", QUESTION in out and choice() == ["off"])
    start("telemetry =\n"); r = subprocess.run(ASK, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    check("sans terminal : pas de question, pas de choix, une ligne avec la commande", r.returncode == 0 and QUESTION not in r.stderr and r.stderr.count("\n") == 1 and "sudo servitor-telemetry" in r.stderr and choice() == [""] and not timer())
    start("telemetry =\n"); out, secs = ask(None); check(f"deux minutes de silence valent non ({secs:.0f} s)", 118 < secs < 130 and choice() == ["off"] and not timer())
    return bad


main()
