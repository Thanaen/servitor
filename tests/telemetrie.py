#!/usr/bin/env python3
"""tests/telemetrie.py <servitor> : le rapport technique. Tout reste ici : une base inventée et un faux destinataire."""
import json, os, pathlib, random, re, shutil, socket, sqlite3, ssl, struct, subprocess, sys, tempfile, threading, time
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT, SCHEMA = ROOT / "deploy/servitor-telemetry", json.loads((ROOT / "site/telemetry.schema.json").read_text())
WEEK = 604800
MONDAY = int(datetime(2027, 1, 11, tzinfo=timezone.utc).timestamp())  # « Now » is after it, so the report covers the 4th to the 10th.
FROM = MONDAY - WEEK
MS, PCT = SCHEMA["properties"]["ms"]["additionalProperties"]["enum"], SCHEMA["properties"]["pct"]["additionalProperties"]["enum"]
TOKENS = SCHEMA["properties"]["tokens"]["additionalProperties"]["enum"]
SECRETS = ["Camille-Nom", "bonjour-le-message", "sk-ant-secret", "claude-modele-x", "outil_interne", "panne-tres-precise", "111222333444"]


class Bridge:
    """Answers as told, and keeps every request. A plan: a code, « reset », « ferme » (closes without a word) or « muet »."""

    def __init__(self, tls=None):
        self.got, self.plan, self.tls, self.sock = [], 204, tls, socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            c, _ = self.sock.accept()
            threading.Thread(target=self.one, args=(c,), daemon=True).start()

    def one(self, c):
        if self.tls:
            try: c = self.tls.wrap_socket(c, server_side=True)
            except OSError: return
        data = b""
        while b"\r\n\r\n" not in data:
            more = c.recv(65536)
            if not more: return
            data += more
        head, body = data.split(b"\r\n\r\n", 1)
        size = int(re.search(rb"(?i)content-length: (\d+)", head)[1])
        while len(body) < size: body += c.recv(65536)
        self.got.append((head.decode(), body.decode()))
        if self.plan == "muet": time.sleep(40)
        elif self.plan == "reset": c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        elif self.plan != "ferme":
            code, extra = self.plan if isinstance(self.plan, tuple) else (self.plan, "")
            c.sendall(f"HTTP/1.1 {code} x\r\n{extra}Content-Length: 0\r\nConnection: close\r\n\r\n".encode())
        c.close()


class Machine:
    def __init__(self, servitor):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="telemetrie-"))
        self.db, self.conf, self.state = self.dir / "s.db", self.dir / "servitor.conf", self.dir / "etat"
        self.state.mkdir(); (self.dir / "bin").mkdir()
        # The real `date`, except for what time it is.
        (self.dir / "bin/date").write_text(f'#!/bin/bash\n[ "$*" = +%s ] && exec cat {self.dir}/now\nexec /usr/bin/date "$@"\n')
        for tool in ("sync", "mv", "curl"): (self.dir / "bin" / tool).write_text(f'#!/bin/bash\necho "{tool} ${{*: -1}}" >> {self.dir}/ordre\nexec /usr/bin/{tool} "$@"\n')
        for tool in (self.dir / "bin").iterdir(): tool.chmod(0o755)
        self.bridge = Bridge()
        self.now(MONDAY + 2 * 86400)
        self.set("on")
        # Without a token the bot stops at once, but it has made its database.
        subprocess.run([servitor, "gateway"], env={"PATH": os.environ["PATH"], "SERVITOR_CONF": str(self.conf)}, capture_output=True, timeout=30)
        self.sql = sqlite3.connect(self.db, isolation_level=None)
        assert self.sql.execute("SELECT value FROM meta WHERE key = 'schema'").fetchone(), "le bot n'a pas créé sa base"
        self.id = 0

    def now(self, at): (self.dir / "now").write_text(f"{int(at)}\n")
    def set(self, choice, port=None): self.lines(f"telemetry = {choice}", port)
    def lines(self, text, port=None): self.conf.write_text(f"db = {self.db}\nsecrets = {self.dir}/aucun/\nproxy = 127.0.0.1:{port or self.bridge.port}\n{text}\n")
    def seen(self, floor=FROM - WEEK, sent="", schema=SCHEMA["properties"]["schema"]["const"]): (self.state / "semaine").write_text(f"{schema} {floor} {sent}".strip() + "\n")
    def week(self): return max(int(x) for x in (self.state / "semaine").read_text().split()[1:])

    def run(self, *args, state=True):
        env = {"PATH": f"{self.dir}/bin:{os.environ['PATH']}", "SERVITOR_CONF": str(self.conf), "LANG": "C.UTF-8", "SERVITOR_ROOT": str(self.dir)}
        if state: env["STATE_DIRECTORY"] = str(self.state)
        return subprocess.run([SCRIPT, *args], env=env, capture_output=True, text=True, timeout=60)

    def send(self):
        """What the bridge received during one passage."""
        before = len(self.bridge.got); r = self.run("send")
        assert r.returncode == 0, r.stderr
        return self.bridge.got[before:]

    def command(self, choice):
        """`on` or `off`, as the owner runs it. Only what needs root or systemd is fake."""
        lib = self.dir / "paquet/deploy/lib.sh"; lib.parent.mkdir(parents=True, exist_ok=True); lib.write_text("OPT=/opt/servitor\nlink_units() { :; }\n")
        link = self.dir / "opt/servitor/current"; link.parent.mkdir(parents=True, exist_ok=True); link.unlink(missing_ok=True); link.symlink_to(self.dir / "paquet")
        for tool, does in (("systemctl", f'echo "$*" >> {self.dir}/systemctl; [ "$1" != is-active ]'), ("setpriv", 'shift 5; exec "$@"'), ("install", ":"), ("ln", ":"), ("chown", ":")):
            (self.dir / "bin" / tool).write_text(f"#!/bin/bash\n{does}\n"); (self.dir / "bin" / tool).chmod(0o755)
        (self.dir / "systemctl").unlink(missing_ok=True); r = self.run(choice); assert r.returncode == 0, r.stderr
        return r.stderr, (self.dir / "systemctl").read_text()

    def turn(self, at=FROM + 3600, tools=(), **over):
        self.id += 1
        t = at * 1000
        row = dict(id=self.id, place_id=1, person_id=1, token=f"sk-ant-secret-{self.id}", model="claude-modele-x", state="fini", error="", started=at, ended=at + 9,
                   version="1.4.61", fault="", tries=0, behind=0, first_in=9000, first_cached=8900, tokens_in=20000, tokens_cached=19000, tokens_out=300,
                   heard_ms=t, taken_ms=t + 90, ready_ms=t + 1000, said_ms=t + 8000, sent_ms=t + 8100, landed_ms=t + 8300) | over
        self.sql.execute(f"INSERT INTO turn({','.join(row)}) VALUES({','.join('?' * len(row))})", list(row.values()))
        for name, ms in tools: self.sql.execute("INSERT INTO tool_call(turn_id, tool, args, ok, result, at, ms) VALUES(?, ?, 'bonjour-le-message', 1, 'sk-ant-secret', ?, ?)", (self.id, name, at, ms))
        return row

    def empty(self):
        for t in ("turn", "tool_call", "message", "outbox", "meta WHERE key LIKE 'hors_ligne:%'"): self.sql.execute(f"DELETE FROM {t}")

    def gateway(self, version="1.4.61", age=7200, cpu=0, kb=1):
        """What the system would say of a running bot. `cpu` is in seconds, half for the program and half for the system."""
        unit, proc = self.dir / "sys/fs/cgroup/system.slice/servitor-gateway.service", self.dir / "proc"
        shutil.rmtree(proc, ignore_errors=True); unit.mkdir(parents=True, exist_ok=True); (proc / "42").mkdir(parents=True)
        hz = os.sysconf("SC_CLK_TCK"); (unit / "cgroup.procs").write_text("42\n"); (proc / "uptime").write_text(f"{50000 + age}.25 1.00\n")
        (proc / "42/stat").write_text(f"42 (un nom) S) S 1 42 42 0 -1 0 1 2 3 4 {cpu * hz // 2} {cpu * hz // 2} 7 7 20 0 9 0 {50000 * hz} 1 1\n")
        (proc / "42/status").write_text(f"Name:\tx\nVmHWM:\t   {kb} kB\nVmRSS:\t 5 kB\n")
        link = self.dir / "opt/servitor/current"; link.parent.mkdir(parents=True, exist_ok=True); link.unlink(missing_ok=True); link.symlink_to(f"/opt/servitor/versions/{version}")

    def report(self):
        self.seen(); got = self.send()
        assert len(got) == 1, got
        return json.loads(got[0][1])


def check(report):
    """The schema, read by hand: the package of Python that knows schemas is not on every machine."""
    P = SCHEMA["properties"]
    assert set(report) == set(SCHEMA["required"]) == set(P), report
    assert report["schema"] == 1 and re.fullmatch(P["week"]["pattern"], report["week"]) and re.fullmatch(P["version"]["pattern"], report["version"])
    assert report["messages"] in P["messages"]["enum"]
    for group in ("ms", "pct", "tokens"):
        for k, v in report[group].items(): assert k in P[group]["propertyNames"]["enum"] and v in P[group]["additionalProperties"]["enum"], (k, v)
    for k, v in report["host"].items(): assert v in P["host"]["properties"][k]["enum"], (k, v)
    for group in ("ms", "tokens"):
        for k, v in report[group].items():
            if k.endswith("_p95"): assert report[group][k[:-3] + "p50"] <= v, k


def up(x, allowed): return next((a for a in allowed if a >= x), allowed[-1])
def rank(xs, p): xs = sorted(xs); return xs[(len(xs) * p + 99) // 100 - 1]


# Each test starts with an empty database, « on », and a last week already handled.
def silence_sans_accord(m):
    for _ in range(30): m.turn()
    for text in ["", "telemetry =", "telemetry = off", "# telemetry = on", "#telemetry = on", "telemetry = On", "telemetry = ON", "telemetry = oui", "telemetry = yes", "telemetry = true",
                 "telemetry = 1", "telemetry = on # oui", 'telemetry = "on"', "telemtry = on", "telemetry on", "telemetry = on\ntelemetry = off", "telemetry = on\ntelemetry =", "xtelemetry = on", "telemetry = on\u2003"]:
        m.lines(text); m.seen()
        for day in range(1, 7):
            m.now(MONDAY + day * 86400); assert m.send() == [], text
        # « on » comes back by hand: that is not an agreement.
        m.set("on"); m.turn(at=MONDAY + 3600)
        for week in (0, 1): m.now(MONDAY + week * WEEK + 6 * 86400); assert m.send() == [], text
    for text in ["telemetry = on", "  telemetry=on  ", "telemetry = off\ntelemetry = on"]:
        m.lines(text); m.seen(); assert len(m.send()) == 1, text
        assert m.send() == [], "deux fois la même semaine"


def seulement_le_service_envoie(m):
    for _ in range(30): m.turn()
    m.seen(); r = m.run("send", state=False)
    assert r.returncode == 2 and not m.bridge.got[m.start:]
    assert m.run("show").returncode == 0 and not m.bridge.got[m.start:]


def accord_perdu(m):
    """« on » in the settings, but no readable agreement: nothing leaves until the command `on`."""
    for week in range(-1, 3): m.turn(at=MONDAY + week * WEEK + 3600)
    for state in [None, "", "abîmé", "1", "1 x", f"{FROM - WEEK}"]:
        m.set("on"); (m.state / "semaine").unlink(missing_ok=True)
        if state is not None: (m.state / "semaine").write_text(state)
        for week in (0, 1): m.now(MONDAY + week * WEEK + 86400); assert m.send() == [], state
        assert "Aucun accord enregistré" in m.run("send").stderr
        out = m.run("show").stdout; assert "Aucun accord enregistré" in out and "Envoi : accepté" not in out
        m.command("on"); assert m.send() == [], "une semaine d'avant l'accord"
        assert "Envoi : accepté" in m.run("show").stdout
        m.now(MONDAY + 2 * WEEK + 86400); assert [json.loads(b)["week"] for _, b in m.send()] == ["2027-01-18"], state


def eteint_par_la_commande(m):
    for week in range(-1, 6): m.turn(at=MONDAY + week * WEEK + 3600)
    # Off by the command, so no passage sees it. Weeks later, the setting and the timer come back by hand.
    m.seen(); assert len(m.send()) == 1; _, asked = m.command("off")
    assert "stop servitor-telemetry.timer servitor-telemetry.service" in asked and "disable -q servitor-telemetry.timer" in asked
    m.set("on")
    for week in (4, 5): m.now(MONDAY + week * WEEK + 86400); assert m.send() == [], "une semaine où l'envoi était éteint"
    # Off then on by the command, in the same week: that week leaves, once, and no week that already left.
    m.seen(FROM - WEEK, FROM); m.set("on"); m.now(MONDAY + 86400); m.command("off"); m.command("on"); assert m.send() == []
    m.now(MONDAY + WEEK + 86400); assert [json.loads(b)["week"] for _, b in m.send()] == ["2027-01-11"] and m.send() == []
    assert str(FROM) in (m.state / "semaine").read_text().split()[2:]
    # A folder that refuses to write: it is off all the same, and it says so.
    (m.state / "semaine.new").mkdir(); said, asked = m.command("off"); (m.state / "semaine.new").rmdir()
    assert "telemetry = off" in m.conf.read_text() and "disable -q servitor-telemetry.timer" in asked and "n'a pas pu être noté" in said and "Plus rien ne part" in said




def chaque_reponse(m):
    for _ in range(30): m.turn()
    again = {503: 1, 429: 1, (502, "x-servitor: dns\r\n"): 1, 204: 0, 504: 0, 400: 0, 404: 0, 405: 0, 413: 0, 415: 0, 408: 0, 200: 0, 202: 0, 301: 0, 500: 0, 502: 0, "ferme": 0, "reset": 0}
    for plan, retried in again.items():
        m.bridge.plan = plan; m.seen(); m.now(MONDAY + 86400)
        assert len(m.send()) == 1, plan
        m.now(MONDAY + 2 * 86400); assert len(m.send()) == retried, plan
        m.bridge.plan = 204; m.now(MONDAY + 3 * 86400); assert len(m.send()) == retried, plan
        m.now(MONDAY + 4 * 86400); assert m.send() == [], plan
    # Nobody listens: the connection never opened.
    with socket.create_server(("127.0.0.1", 0)) as s: free = s.getsockname()[1]
    m.set("on", free); m.seen(); assert m.send() == []
    m.set("on"); assert len(m.send()) == 1


def destinataire_muet(m):
    for _ in range(30): m.turn()
    m.bridge.plan = "muet"; m.seen(); began = time.time()
    assert len(m.send()) == 1 and 19 < time.time() - began < 25
    m.bridge.plan = 204; assert m.send() == []


def rien_que_les_champs(m):
    m.sql.execute("INSERT OR REPLACE INTO person(id, discord_id, name) VALUES(1, '111222333444', 'Camille-Nom')")
    for i in range(1, 200): m.sql.execute("INSERT INTO message(place_id, person_id, discord_id, author, body, state, at) VALUES(1, 1, ?, 'Camille-Nom', 'bonjour-le-message', 'vu', ?)", (f"111222333444{i}", FROM))
    for i in range(150): m.turn(tools=[("outil_interne", 50)], error="panne-tres-precise" if i % 9 == 0 else "", fault="panne" if i % 9 == 0 else "", state="echec" if i % 9 == 0 else "fini")
    m.seen(); (head, body), = m.send(); report = json.loads(body); check(report)
    assert not [s for s in SECRETS if s in head + body]
    assert len(body) < 2048 and len(report["ms"]) == 14 and len(report["tokens"]) == 3 and len(report["pct"]) == 5
    # Whole numbers only: the bridge refuses 10000.0 and 1e4.
    assert all(re.fullmatch(r"0|[1-9][0-9]*", n) for n in re.findall(r"(?<=:)[^\"{}\[\],]+", body)), body
    names = {line.split(":")[0].lower() for line in head.split("\r\n")[1:]}
    assert names == {"host", "accept", "user-agent", "content-type", "x-upstream", "content-length"} and "User-Agent: servitor\r\n" in head
    assert head.startswith("POST /v1/report HTTP/1.1") and "x-upstream: telemetry.thanaen.dev" in head
    show = m.run("show").stdout
    assert body in show.split("\n"), "« show » ne montre pas le texte envoyé"
    assert not [s for s in SECRETS if s in show]


def valeurs_justes(m):
    r = random.Random(7)
    for size in (20, 99, 100, 137, 500):
        m.empty(); rows, tools = [], []
        for i in range(size):
            at = FROM + r.randrange(WEEK); t = at * 1000; steps = [int(r.lognormvariate(mu, 1.2)) for mu in (5, 7, 9, 5, 5)]
            dates = [t + sum(steps[:k]) for k in range(6)]
            used = [("outil_interne", r.randrange(3000)) for _ in range(r.randrange(3))]
            first = r.randrange(1, 90000); total = first + r.randrange(200000)
            rows.append(m.turn(at, used + [("WebSearch", 99999)], tries=int(r.random() < .1), behind=int(r.random() < .3), first_in=first, first_cached=r.randrange(first), tokens_in=total,
                               tokens_cached=r.randrange(total), tokens_out=r.randrange(1, 9000), **dict(zip(("heard_ms", "taken_ms", "ready_ms", "said_ms", "sent_ms", "landed_ms"), dates))))
            if used: tools.append(sum(ms for _, ms in used))
        # None of these counts.
        for over in (dict(state="stop"), dict(state="actif"), dict(state="arrete"), dict(state="perdu", fault=""), dict(version=""), dict(model=""), dict(job_run_id=4), dict(person_id=0), dict(at=FROM - 1), dict(at=MONDAY)):
            for _ in range(40): m.turn(**{"at": FROM + 5, "landed_ms": FROM * 1000 + 9 ** 9, "first_cached": 0, "tries": 1, "fault": "panne", **over})
        got = m.report(); check(got)
        def gap(a, b, some=lambda x: True): return [x[b] - x[a] for x in rows if some(x)]
        ms = dict(answer=gap("heard_ms", "landed_ms"), wait=gap("heard_ms", "taken_ms", lambda x: not x["behind"]), start=gap("taken_ms", "ready_ms"), model=gap("ready_ms", "said_ms"), tools=tools, send=gap("said_ms", "sent_ms"), discord=gap("sent_ms", "landed_ms"))
        want = {f"{k}_p{p}": up(rank(v, p), MS) for k, v in ms.items() for p, least in ((50, 20), (95, 100)) if len(v) >= least}
        assert got["ms"] == want, (size, got["ms"], want)
        want = {f"{k}_p{p}": up(rank([x[c] for x in rows], p), TOKENS) for k, c, p, least in (("context", "first_in", 50, 20), ("context", "first_in", 95, 100), ("output", "tokens_out", 50, 20)) if size >= least}
        assert got["tokens"] == want, (size, got["tokens"], want)
        exact = dict(cache_first=sum(x["first_cached"] for x in rows) / sum(x["first_in"] for x in rows), cache_turn=sum(x["tokens_cached"] for x in rows) / sum(x["tokens_in"] for x in rows),
                     cache_cold=sum(x["first_cached"] * 2 < x["first_in"] for x in rows) / size, failed=0, retried=sum(x["tries"] > 0 for x in rows) / size)
        assert got["pct"] == {k: min(PCT, key=lambda a: abs(a - 100 * v)) for k, v in exact.items()}, (size, got["pct"], exact)


def seuils(m):
    for size, p50, p95 in ((1, 0, 0), (19, 0, 0), (20, 1, 0), (99, 1, 0), (100, 1, 1)):
        m.empty()
        for _ in range(size): m.turn(tools=[("outil_interne", 5)])
        got = m.report(); check(got)
        assert len(got["ms"]) == 7 * (p50 + p95) and len(got["pct"]) == 5 * p50 and len(got["tokens"]) == 2 * p50 + p95, (size, got)
    # Each value counts what it measures, not the turns of the week.
    m.empty()
    for i in range(100): m.turn(heard_ms=FROM * 1000 if i < 19 else 0, taken_ms=FROM * 1000 + 90, landed_ms=FROM * 1000 + 99999)
    assert not {"answer_p50", "wait_p50"} & set(m.report()["ms"])


def arrondis(m):
    for value, shown in ((0, 50), (50, 50), (51, 100), (10000, 10000), (10001, 20000), (1800000, 1800000), (9999999, 1800000)):
        m.empty()
        for _ in range(20): m.turn(sent_ms=FROM * 1000 + 1, landed_ms=FROM * 1000 + 1 + value)
        assert m.report()["ms"]["discord_p50"] == shown, value
    m.turn(at=FROM - 9)  # It already counted before that week.
    for seconds, shown in ((0, 0), (1, 1), (60, 1), (61, 5), (3600, 60), (14401, 1440), (9999999, 10080)):
        m.sql.execute("DELETE FROM meta WHERE key LIKE 'hors_ligne:%'")
        if seconds: m.sql.execute("INSERT INTO meta VALUES(?, ?), (?, '5000')", (f"hors_ligne:{FROM // 86400}", str(seconds), f"hors_ligne:{MONDAY // 86400}"))
        assert m.report()["host"]["offline_min"] == shown, seconds
    for last, shown in ((0, "<10k"), (9999, "<10k"), (10000, "10k-100k"), (99999, "10k-100k"), (100000, ">=100k")):
        m.sql.execute("DELETE FROM message")
        if last: m.sql.execute("INSERT INTO message(id, place_id, person_id, author, body, state, at) VALUES(?, 1, 1, 'x', 'x', 'vu', 1)", (last,))
        assert m.report()["messages"] == shown, last


def memoire_et_processeur(m):
    for _ in range(30): m.turn()
    for kb, memory in ((1, 32), (32 * 1024, 32), (32 * 1024 + 1, 64), (700 * 1024, 768), (9 * 1024 * 1024, 4096)):
        m.gateway(kb=kb); assert m.report()["host"]["memory_mb"] == memory, kb
    for cpu, percent in ((0, 0), (36, 0), (108, 1), (720, 10), (7200, 100), (20000, 100)):
        m.gateway(cpu=cpu); got = m.report(); check(got); assert got["host"]["cpu_pct"] == percent, cpu
    m.gateway(age=3599); assert m.report()["host"] == {}, "la première heure ne dit rien"
    # Updated since the measured week: the memory of the new version is not that of the version in the report.
    m.gateway(version="1.5.0"); assert m.report()["host"] == {}
    for _ in range(40): m.turn(version="1.5.0")
    got = m.report(); assert got["version"] == "1.5.0" and set(got["host"]) == {"memory_mb", "cpu_pct"}
    out = m.run("show").stdout; assert re.search(r"version 1\.5\.0, depuis son démarrage", out), out
    shutil.rmtree(m.dir / "proc")


def erreurs_et_quota(m):
    for i in range(100):
        kind = "panne" if i < 5 else "coupure" if i < 10 else "quota" if i < 60 else ""
        m.turn(fault=kind, state="perdu" if kind == "coupure" else "echec" if kind else "fini")
    assert m.report()["pct"]["failed"] == 20  # 10 of 50: an exhausted quota is not a failure of the bot.


def semaine_calme(m):
    m.seen(); assert m.send() == [], "aucune activité"
    for _ in range(5): m.turn(job_run_id=3)
    got = m.report(); check(got)
    assert got["ms"] == got["pct"] == got["tokens"] == {} and got["host"] == {} and got["version"] == "1.4.61"
    m.empty()
    m.turn(state="echec", fault="panne"); m.seen(); assert m.send() == []


def version(m):
    m.turn(version="1.4.60"); m.turn(version="1.5.0"); m.turn(version="1.6.0", at=MONDAY)
    assert m.report()["version"] == "1.5.0"
    # Two versions in the same week: the numbers are those of the version in the report, and of no other.
    for slow, fast in ((30, 25), (25, 30)):
        m.empty()
        for _ in range(slow): m.turn(version="1.4.60", heard_ms=FROM * 1000, landed_ms=FROM * 1000 + 50000, first_cached=0, tokens_out=90000, tries=1)
        for _ in range(3): m.turn(version="1.4.60", state="echec", fault="panne")
        for _ in range(fast): m.turn(version="1.5.0", heard_ms=FROM * 1000, landed_ms=FROM * 1000 + 900)
        got = m.report(); check(got); old = slow > fast
        assert got["version"] == ("1.4.60" if old else "1.5.0") and got["ms"]["answer_p50"] == (60000 if old else 1200) and got["pct"]["failed"] == (10 if old else 0) and got["pct"]["retried"] == (100 if old else 0) and got["pct"]["cache_cold"] == (90 if old else 0), got
    # Automations alone still say which version runs.
    m.empty(); m.turn(version="1.4.60", job_run_id=2); m.turn(version="1.5.0", job_run_id=2); assert m.report()["version"] == "1.5.0"
    for odd in ("dev", "1.4", "01.4.6", "1.4.06", "1.4.6-rc1", "1.4.6\n", "Camille-Nom", "1234.1.1"):
        m.empty(); m.turn(version=odd); m.seen(); assert m.send() == [], odd
    m.empty(); m.turn(version="0.0.0"); assert m.report()["version"] == "0.0.0"


def autour_de_lundi(m):
    for _ in range(3): m.turn(); m.turn(at=MONDAY + 3600)
    for at, sent in ((MONDAY, 0), (MONDAY + 599, 0), (MONDAY + 600, 1), (MONDAY + WEEK - 601, 1), (MONDAY + WEEK - 600, 0), (MONDAY + WEEK - 1, 0)):
        m.seen(); m.now(at); got = m.send(); assert len(got) == sent, at - MONDAY
        assert not sent or json.loads(got[0][1])["week"] == "2027-01-04"
        assert m.week() == (FROM if sent else FROM - WEEK), "un passage trop proche de lundi ne perd pas le rapport"
    m.seen(); m.now(MONDAY + WEEK + 601); assert json.loads(m.send()[0][1])["week"] == "2027-01-11"


def horloge_fausse(m):
    for week in range(-1, 9): m.turn(at=MONDAY + week * WEEK + 3600)
    def on(at): m.now(MONDAY + at * WEEK + 86400); return [json.loads(b)["week"] for _, b in m.send()]
    m.seen(); assert on(0) == ["2027-01-04"]
    # Weeks ahead for a day: its report left, and the real weeks still come, each once.
    assert on(5) == ["2027-02-08"] and on(0) == [] and on(1) == ["2027-01-11"] and on(2) == ["2027-01-18"]
    assert on(-1) == [], "l'horloge a reculé avant l'accord"
    assert on(3) == ["2027-01-25"] and on(4) == ["2027-02-01"] and on(5) == [] and on(6) == ["2027-02-15"]
    # The agreement itself is dated by a wrong clock: nothing leaves, and both commands say how to repair it.
    m.seen(MONDAY + 5 * WEEK); assert on(1) == [] and "L'accord est daté du futur" in m.run("send").stderr
    out = m.run("show").stdout; assert "sudo servitor-telemetry on" in out and "Envoi : accepté" not in out
    # Off during that time, then `on`: still nothing from the weeks without an agreement, nor from a week that left.
    m.set("off"); m.seen(FROM - WEEK, FROM); on(1); m.command("on"); assert on(1) == [] and on(0) == [] and on(2) == ["2027-01-18"] and on(3) == ["2027-01-25"]


def un_autre_rapport_redemande_l_accord(m):
    for _ in range(3): m.turn()
    for schema in (2, 9): m.seen(schema=schema); assert m.send() == [] and "a changé depuis ton accord" in m.run("send").stderr and "a changé depuis ton accord" in m.run("show").stdout
    m.seen(); assert len(m.send()) == 1


def coupure_de_courant(m):
    """What a sent report leaves on the disk before it goes. Without both `sync`, a power cut brings the older week back."""
    m.turn(); m.seen(); log = m.dir / "ordre"; log.unlink(missing_ok=True); assert len(m.send()) == 1
    names = [re.sub(r"\S*/", "", line) for line in log.read_text().splitlines()]
    assert names == ["sync semaine.new", "mv semaine", "sync etat", "curl report"], names
    # A disk that refuses to write: then nothing leaves.
    m.seen(); m.state.chmod(0o500); n = len(m.bridge.got); r = m.run("send"); m.state.chmod(0o700)
    assert os.getuid() == 0 or r.returncode != 0 and len(m.bridge.got) == n


def coupures_de_discord(m):
    """Minutes offline are only said when they were counted all week long."""
    for _ in range(3): m.turn()
    assert "offline_min" not in m.report()["host"] and "pas mesuré toute la semaine" in m.run("show").stdout, "installé cette semaine-là"
    m.turn(at=FROM - 5, version=""); assert "offline_min" not in m.report()["host"], "la version d'avant ne comptait pas"
    m.turn(at=FROM - 4); assert m.report()["host"] == {"offline_min": 0}
    m.turn(version="", place_id=0, person_id=0)  # `servitor-doctor` leaves this.
    m.sql.execute("INSERT INTO meta VALUES(?, '61')", (f"hors_ligne:{FROM // 86400}",)); assert m.report()["host"] == {"offline_min": 5}
    m.turn(at=FROM + 9, version=""); assert "offline_min" not in m.report()["host"], "retour à une version qui ne compte pas"


def par_la_vraie_sortie(m):
    """The settings of HAProxy as they ship, except its addresses: a fake DNS, a fake authority, and 127.0.0.1 let through."""
    for _ in range(3): m.turn()
    d = m.dir; make = lambda *a: subprocess.run(["openssl", *a], check=True, capture_output=True, cwd=d)
    for ca in ("vraie", "fausse"):
        make("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{ca}.key", "-out", f"{ca}.pem", "-days", "2", "-subj", f"/CN={ca}", "-addext", "subjectAltName=DNS:telemetry.thanaen.dev")
    good, wrong = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER), ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    good.load_cert_chain(d / "vraie.pem", d / "vraie.key"); wrong.load_cert_chain(d / "fausse.pem", d / "fausse.key")
    dns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); dns.bind(("127.0.0.1", 0)); known = [True]
    def names():
        while True:
            q, who = dns.recvfrom(4096); end = q.index(b"\0", 12) + 5
            yes = known[0] and q[end - 4:end - 2] == b"\0\1"
            dns.sendto(q[:2] + (b"\x81\x80" if known[0] else b"\x81\x83") + b"\0\1" + (b"\0\1" if yes else b"\0\0") + b"\0\0\0\0" + q[12:end] + (b"\xc0\x0c\0\1\0\1\0\0\0\1\0\4\x7f\0\0\1" if yes else b""), who)
    threading.Thread(target=names, daemon=True).start()
    def through(target, found=True, patience="120s"):
        known[0] = found
        with socket.create_server(("127.0.0.1", 0)) as s: port = s.getsockname()[1]
        text = (ROOT / "deploy/haproxy.cfg").read_text()
        for old, new in (("parse-resolv-conf", f"nameserver faux 127.0.0.1:{dns.getsockname()[1]}"), ("127.0.0.1:18443", f"127.0.0.1:{port}"), ("127.0.0.0/8 ", ""), ("int(443)", f"int({target})"),
                         ("/etc/ssl/certs/ca-certificates.crt", str(d / "vraie.pem")), ("timeout server 120s", f"timeout server {patience}")):
            assert text.count(old) == 1, old; text = text.replace(old, new)
        (d / "haproxy.cfg").write_text(text)
        p = subprocess.Popen(["haproxy", "-f", d / "haproxy.cfg"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", port)).close(); break
            except OSError: time.sleep(.05)
        m.seen(); m.set("on", port); m.now(MONDAY + 86400); r = m.run("send"); p.terminate(); p.wait()
        assert r.returncode == 0, r.stderr
        return "relance" if m.week() < FROM else "fini"
    b = Bridge(good)
    assert through(b.port) == "fini" and len(b.got) == 1
    head = b.got[0][0]; assert re.search(r"(?i)\r\nhost: telemetry.thanaen.dev\r\n", head + "\r\n") and "servitor" in head and not re.search(r"(?i)x-upstream|forwarded|x-real-ip|127\.0\.0\.1", head), head
    for plan, want in ((503, "relance"), (429, "relance"), (504, "fini"), (502, "fini"), ((502, "x-servitor: dns\r\n"), "fini"), (400, "fini"), ("ferme", "fini"), ("reset", "fini")):
        b.plan = plan; n = len(b.got); assert through(b.port) == want and len(b.got) == n + 1, plan
    b.plan = "muet"; assert through(b.port, patience="2s") == "fini"
    n = len(b.got); assert through(b.port, found=False) == "relance" and len(b.got) == n, "adresse introuvable"
    assert through(Bridge(wrong).port) == "relance", "certificat refusé"
    with socket.create_server(("127.0.0.1", 0)) as s: free = s.getsockname()[1]
    assert through(free) == "relance", "personne n'écoute"
    dns.close()


def meme_proxy_que_le_bot(m):
    """What the bot refuses as `proxy` does not count here either: the last good line does, or the default."""
    m.turn(); curl = m.dir / "bin/curl"; real = curl.read_text(); url = m.dir / "url"
    curl.write_text(f'#!/bin/bash\necho "${{*: -1}}" > {url}\nexit 7\n')
    def asked(*values):
        m.conf.write_text(f"db = {m.db}\ntelemetry = on\n" + "".join(f"proxy = {v}\n" for v in values)); m.seen(); url.unlink(missing_ok=True)
        r = m.run("send"); assert r.returncode == 0, r.stderr
        return url.read_text().strip().removeprefix("http://").removesuffix("/v1/report")
    try:
        for good in ("10.0.0.2:8080", "255.249.199.99:65535", "0.0.0.0:0", "192.168.1.10:59999"): assert asked(good) == good, good
        for no in ("localhost:18443", "pont.exemple.fr:80", "127.0.0.1", "127.0.0.1:", "", "127.1:18443", "[::1]:18443", "::1", "999.1.1.1:80", "1.1.1.256:80", "1.2.3.4.5:80", "1.2.3.4:99999", "1.2.3.4:65536",
                   "01.2.3.4:80", "1.2.3.4:080", "1.2.3.4:+80", "1.2.3.4: 80", "1.2.3.4:80x", "1.2.3.4:80/x", "x1.2.3.4:80", "1a2b3c4:80", "http://1.2.3.4:80", "a@1.2.3.4:80", "1.2.3.4:80\u2003", "x\0"):
            assert asked(no) == "127.0.0.1:18443", (no, asked(no)); assert asked("10.0.0.2:8080", no) == "10.0.0.2:8080", no
        assert asked() == "127.0.0.1:18443" and asked("10.0.0.2:8080", "10.0.0.3:8080") == "10.0.0.3:8080"
    finally: curl.write_text(real)


def base_illisible(m):
    m.turn(); m.seen(); m.db.rename(m.dir / "ailleurs")
    r = m.run("send"); (m.dir / "ailleurs").rename(m.db)
    assert r.returncode != 0 and m.week() == FROM - WEEK and len(m.send()) == 1


def montre_les_mesures(m):
    for i in range(30): m.turn(tools=[("outil_interne", 120)], at=FROM + i)
    for _ in range(3): m.turn(at=MONDAY + 86400, sent_ms=1, landed_ms=78)
    m.set(""); out = m.run("show").stdout
    assert re.search(r"attente totale \(ms\) +8300 +8300 +30\n", out) and re.search(r"cache, première requête +98.9 % +30\n", out) and "restent sur cette machine" in out and "rien ne part" in out, out
    # Fewer answers than the report asks for are still shown here.
    out = m.run("show", "2").stdout; assert re.search(r"  Discord +77 +77 +3\n", out), out
    for odd in ("0", "100", "x", "1;2", "-1"): assert m.run("show", odd).returncode == 2
    m.empty(); out = m.run("show"); assert out.returncode == 0 and "aucune réponse mesurée" in out.stdout


def main():
    m, bad = Machine(sys.argv[1]), 0
    tests = [silence_sans_accord, seulement_le_service_envoie, accord_perdu, eteint_par_la_commande, chaque_reponse, destinataire_muet, rien_que_les_champs, valeurs_justes, seuils, arrondis, memoire_et_processeur, erreurs_et_quota, semaine_calme, version,
             autour_de_lundi, horloge_fausse, un_autre_rapport_redemande_l_accord, coupure_de_courant, coupures_de_discord, par_la_vraie_sortie, meme_proxy_que_le_bot, base_illisible, montre_les_mesures]
    for t in tests:
        m.empty(); m.set("on"); m.now(MONDAY + 2 * 86400); m.seen(); m.bridge.plan = 204; m.start = len(m.bridge.got)
        try: t(m); print(f"ok    {t.__name__}", flush=True)
        except Exception as e: bad += 1; print(f"ECHEC {t.__name__} : {type(e).__name__} {e}", flush=True)
    m.sql.close(); shutil.rmtree(m.dir)
    sys.exit(bad > 0)


main()
