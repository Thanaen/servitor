"""Mesure les souvenirs que chaque message met sous les yeux du modèle : le fait utile y est-il, et combien d'autres avec lui.
Le vrai petit modèle range les souvenirs, et le vrai modèle répond aux questions marquées. Root, sur une machine où servitor
est installé. Usage : souvenirs.py [binaire], pour comparer deux versions."""
import asyncio, json, os, re, shutil, sqlite3, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); BIN = sys.argv[1] if sys.argv[1:] else HERE + "/../dist/servitor"; sys.path.insert(0, HERE + "/e2e")
from run import real_world
# Le vrai `claude` range et répond aux questions marquées. Pour les autres, seule la demande compte : le faux répond.
real = tempfile.mkdtemp(prefix="souvenirs-")
open(real + "/claude", "w").write(f'''#!/usr/bin/env python3
import json, os, subprocess, sys
line = sys.stdin.buffer.readline(); text = "\\n".join(b.get("text", "") for b in json.loads(line)["message"]["content"]) if line.strip() else ""
true = "<nouveaux_messages>" not in text or os.path.exists("{real}/vrai")
if "<nouveaux_messages>" in text: open("{real}/demande", "w").write(text)
p = subprocess.Popen(["/opt/servitor/claude/current/claude" if true else "{HERE}/e2e/claude", *sys.argv[1:]], stdin=subprocess.PIPE)
p.stdin.write(line); p.stdin.flush()
while chunk := os.read(0, 65536): p.stdin.write(chunk); p.stdin.flush()
p.stdin.close(); sys.exit(p.wait())
'''); os.chmod(real + "/claude", 0o755)

BANDS = "Ormeval,Pierrelune,Les Vagues,Nocturama,Brumaire,Kestrel,Volt Sainte,Mirador,Aubépine,Granite".split(","); PLACES = "Bercy,l'Olympia,le Trianon,le Zénith,la Cigale".split(",")
FACTS = [("mots-clés : santé, allergie, manger", "Ana est allergique aux fruits à coque."), ("mots-clés : famille, prénom", "Le conjoint d'Ana s'appelle Marius, surnommé Mimi dans le chat."), ("mots-clés : style, réponse", "Ana ne veut jamais de tiret long dans les messages."), ("mots-clés : santé", "Leo, l'ami d'Ana, est diabétique."),
    ("mots-clés : trajet, hôtel, message", "Pour les concerts à Bercy, le groupe dort à l'hôtel Ibis de la rue de Bercy."), ("mots-clés : jeu, soirée", "Ana joue à Factorio le jeudi soir avec Leo."), ("mots-clés : livre, lecture", "Ana lit la série Les Maîtres du Vent, elle en est au tome 4."), ("mots-clés : cadeau, anniversaire", "L'anniversaire de Marius est le 14 mars."),
    ("mots-clés : travail", "Ana est infirmière de nuit à Rennes."), ("mots-clés : animal", "Le chat d'Ana s'appelle Pixel, il a neuf ans."), ("mots-clés : ordinateur, outils, serveur", "Le serveur de films d'Ana tourne sous Jellyfin, sur une machine nommée grenier."), ("mots-clés : cuisine", "Ana a un four à pizza Ooni depuis l'été."),
    ("mots-clés : voyage", "Ana et Marius partent au Japon en avril 2027."), ("mots-clés : sport", "Ana court le semi-marathon de Rennes en octobre."), ("mots-clés : procédure, publier, affiche", "Pour publier une affiche : 1. la réduire à 1080 pixels, 2. l'envoyer dans le salon affiches, 3. épingler le message."), ("mots-clés : lieu", "Ana habitait à Brest."), ("mots-clés : animal, chat", "Pixel est le chat d'Ana."), ("mots-clés : santé, repas", "Ana fait une allergie aux fruits à coque, aux noisettes et aux amandes surtout."), ("mots-clés : lieu, déménagement", "Ana n'habite plus à Brest : elle vit à Rennes depuis 2025.")]
FACTS += [(f"mots-clés : concert, {b}, message, heure", f"Ana a vu {b} à {PLACES[(i + k) % 5]} en 20{10 + (3 * i + k) % 16}, et {('a adoré', 'a trouvé le son trop fort', 'y est allée avec Leo', 'a acheté le disque', 'aimerait y retourner')[(i + 2 * k) % 5]}.") for i, b in enumerate(BANDS) for k in range(6)]
FACTS += [(f"mots-clés : film, cinéma, soir, message", f"Ana a noté {(7 * i) % 10}/10 le film « {t} »{(', vu avec Marius', ', vu seule', '')[i % 3]}.") for i, t in enumerate("La Digue,Minuit Pile,Le Phare Vert,Sous la Cendre,Trois Hivers,Le Dernier Bac,Orage,La Pesée,Les Absents,Nord,Un Été Court,Le Guet,Racines,Contre-jour,La Meute,Verre,Le Seuil,Avril,Le Puits,Marée Basse,Carton,Fugue,La Vigie,Zone Bleue,Le Banc,Lisière,Écho,Sel,Le Relais,Tamis,Galets,Le Quai,Ambre,Cobalt,Safran,Le Rail,Mistral,Tocsin,Braise,Givre".split(","))]
# Le message, le fait qu'il demande, et vrai quand le modèle répond pour de bon.
ASKED = [("j'ai envie de faire des macarons dimanche, une recette ?", "fruits à coque", 1), ("on se fait un pesto ce soir ?", "fruits à coque", 0), ("Mimi t'a répondu ?", "Mimi", 0), ("tu peux m'écrire un petit mot pour le voisin ?", "tiret long", 1), ("Leo vient goûter, je prends quoi comme dessert ?", "diabétique", 1),
    ("on dort où pour le concert à Bercy ?", "Ibis", 1), ("faut que je relance Factorio", "Factorio", 0), ("je commence le prochain tome des Maîtres du Vent", "tome 4", 0), ("c'est quand déjà l'anniversaire de Marius ?", "14 mars", 1), ("je suis crevée, sale nuit au boulot", "infirmière", 0), ("Pixel a encore vomi", "neuf ans", 0),
    ("Jellyfin ne démarre plus", "grenier", 0), ("idée de pizza ?", "Ooni", 0), ("on prépare le Japon ?", "avril 2027", 0), ("tu publies l'affiche ?", "1080", 0), ("j'habite où déjà ?", "Rennes depuis 2025", 1), ("tu te souviens de Nocturama ?", "Nocturama", 0), ("j'avais pensé quoi de Contre-jour ?", "Contre-jour", 0),
    ("salut", "", 0), ("merci !", "", 0), ("il est quelle heure à Tokyo ?", "", 0), ("rappelle-moi demain à 9h d'appeler le garage", "", 0), ("mdr", "", 0), ("tu peux corriger ce message : je serais en retard", "", 0), ("combien font 12 % de 340 ?", "", 0), ("tu as quoi comme outils ?", "", 0), ("bonne nuit", "", 0)]

async def main():
    w = real_world(BIN, real)
    try:
        await w.start(); await w.ask("bonjour"); db = sqlite3.connect(w.dir + "/db", timeout=20)
        db.executemany("insert into memory(place_id, person_id, about, scope, body, trust, source, state, created, updated) values(1, 1, ?, 'lieu', ?, 80, 'hermes:fait', 'actif', 1, ?)", [(a, b, i + 1) for i, (a, b) in enumerate(FACTS)]); db.execute("update turn set started = started - 7200"); db.commit()
        if "rank" in [r[1] for r in db.execute("pragma table_info(memory)")]:
            began = time.time(); await w.until(lambda: not w.sql("select 1 from memory where rank = 0"), "rangement", 900); print(f"rangés en {time.time() - began:.0f} s")
            print("toujours :", *[f"\n  {x[0]}" for x in w.sql("select body from memory where rank = 2")]); print("sujets :", w.sql("select topic, count(*) from memory where same_as = 0 group by 1 order by 2 desc"))
            print("remplacés :", w.sql("select a.body, b.body from memory a join memory b on b.id = a.same_as")); print("procédures :", w.sql("select name, body from skill"))
        hit = reach = need = other = size = 0; empty = []
        for text, fact, true in ASKED:
            open(real + "/vrai", "w").close() if true else os.path.exists(real + "/vrai") and os.unlink(real + "/vrai")
            n = len(w.sent); await w.say(text); await w.until(lambda: len(w.sent) > n and not w.sql("select 1 from turn where state = 'actif'"), "réponse", 180)
            seen = "\n".join(re.findall(r"<souvenirs(?:_du_jour|_utiles)?>\n.*?</souvenirs(?:_du_jour|_utiles)?>", open(real + "/demande").read(), re.S)); lines = re.findall(r"^\d+\. .*$", seen, re.M); good = [l for l in lines if fact and fact in l]
            subjects = (re.search(r"^Tu en sais plus.*$", seen, re.M) or [""])[0]; topic = [t for t, in w.sql(f"select topic from memory where instr(body, '{fact}')")] if fact and subjects else []
            near = bool(good) or any(t and t in subjects for t in topic) or bool(fact and w.sql(f"select 1 from skill where instr(body, '{fact}')"))
            size += len(seen.encode()); other += len(lines) - len(good); need += bool(fact); hit += bool(good); reach += bool(fact) and near
            print(f"{'  ' if not fact else '✓ ' if good else '~ ' if near else '✗ '}{len(lines):3} souvenirs, {len(seen.encode()):6} octets | {text}" + (f"\n      → {' / '.join(x['content'] for x in w.sent[n:])[:400]!r} {w.sql('select tool, args from tool_call where turn_id = (select max(id) from turn where person_id <> 0)')}" if true else ""), flush=True)
        print(f"fait sous les yeux : {hit}/{need}, à un outil près : {reach}/{need}, souvenirs sans rapport par message : {other / len(ASKED):.1f}, octets par message : {size // len(ASKED)}")
    finally: await w.stop(); shutil.rmtree(real)
asyncio.run(main())
