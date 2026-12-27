"""Mesure ce que le cache de Claude relit d'un tour à l'autre, avec le vrai modèle et le faux Discord.
Root, sur une machine où servitor est installé. Usage : cache.py [binaire], pour comparer deux versions."""
import asyncio, glob, json, os, random, shutil, sqlite3, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); BIN = sys.argv[1] if sys.argv[1:] else HERE + "/../dist/servitor"; sys.path.insert(0, HERE + "/e2e")
from run import ME, real_world
# Le vrai `claude`, dont chaque réponse est gardée.
real = tempfile.mkdtemp(prefix="cache-")
open(real + "/claude", "w").write(f'#!/bin/sh\n/opt/servitor/claude/current/claude "$@" | tee {real}/$(date +%s%N).json\n'); os.chmod(real + "/claude", 0o755)

STEPS = [("1", "@Moka on mange quoi ce soir ?"), ("2", "@Moka et pour le dessert ?"), ("2", "@Moka retiens que je n'aime pas la coriandre"), ("1", "@Moka une idée de film ?"), ("2", "@Moka plutôt une comédie"), ("1", "@Moka ok, bonne soirée")]
WORDS = "on se retrouve samedi pour le marché puis la maison avec les enfants si le temps reste beau sinon dimanche chez mamie vers midi".split()

def usage(path):
    """Première requête du tour, puis tout le tour."""
    lines = [json.loads(l) for l in open(path) if l.startswith("{")]
    first = next((x["message"]["usage"] for x in lines if x["type"] == "assistant"), None); last = next((x["usage"] for x in reversed(lines) if x["type"] == "result"), None)
    if not first or not last: return None
    return [[u.get("cache_read_input_tokens", 0), u.get("cache_creation_input_tokens", 0), u.get("input_tokens", 0)] for u in (first, last)]

async def measure():
    rnd = random.Random(time.time_ns()); w = real_world(BIN, real); chan = dict(channel="c1", guild="g"); text = lambda: " ".join(rnd.choices(WORDS, k=25))
    try:
        await w.start()
        for i in range(60): await w.say(text(), who="12"[i % 2], **chan)
        await w.until(lambda: w.sql("select count(*) from message")[0][0] == 60, "historique")
        db = sqlite3.connect(w.dir + "/db", timeout=10); place = db.execute("select id from place where discord_id = 'c1'").fetchone()[0]
        db.executemany("insert into memory(place_id, person_id, about, scope, body, trust, source, state, created, updated) values(?, 1, '', 'lieu', ?, 50, 'membre', 'actif', 1, ?)", [(place, text(), i + 1) for i in range(40)]); db.commit(); db.close()
        print("tour | première requête : relu, écrit, neuf | tour entier : relu, écrit, neuf"); later = []
        for i, (who, say) in enumerate(STEPS):
            done = len(glob.glob(real + "/*.json")); await w.say(say.replace("@Moka", f"<@{ME}>"), who=who, **chan)
            await w.until(lambda: len(glob.glob(real + "/*.json")) > done and not w.sql("select 1 from turn where state = 'actif'") and not w.sql("select 1 from outbox where state <> 'envoye'") , "réponse", 120)
            u = usage(sorted(glob.glob(real + "/*.json"))[-1]); print(f"{i + 1:4} | {u and u[0]} | {u and u[1]}", flush=True)
            assert u, "tour sans mesure"
            if i: later.append(u[0])
        total = [sum(x) for x in zip(*later)]; print(f"tours 2 et suivants, première requête : {100 * total[0] // sum(total)} % relus, {total[1] // len(later)} jetons écrits par tour")
        print("mesuré par Servitor :", w.sql("select first_cached, first_in from turn"))
        print("erreurs :", w.sql("select error from turn where error <> ''"))
    finally: await w.stop(); shutil.rmtree(real)
asyncio.run(measure())
