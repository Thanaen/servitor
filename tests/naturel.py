"""Plays group talks with the real model against the fake Discord, to read how the bot sounds. Root, on a machine with servitor installed."""
import asyncio, json, os, sys, time, urllib.parse
from aiohttp import web
WANT = sys.argv[1] if sys.argv[1:] else ""
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + "/e2e")
from run import ME, real_world
A,L,Z="1","2","3"
def shared_watch():
    """A service whose data counts for the whole group: a member's taste changes what everybody gets."""
    text={"type":"string"}
    tools=[{"name":"lire_fichier","description":"Lit une donnée de la veille concerts du groupe (artist-scores.json, feed-state.json).","inputSchema":{"type":"object","properties":{"fichier":text},"required":["fichier"]}},
        {"name":"modifier_donnees","description":"Change une valeur dans une donnée de la veille concerts, avec preuve seulement. chemin est la liste des clés.","inputSchema":{"type":"object","properties":{"fichier":text,"chemin":{"type":"array","items":text},"valeur":{}},"required":["fichier","chemin","valeur"]}}]
    data={"artist-scores.json":{"artists":{"Magma":{"score":2,"reason":"Concert complet la dernière fois"}}},"feed-state.json":{"events":[{"artist":"Gojira","date":"2027-03-03","venue":"Zénith de Paris"},{"artist":"Magma","date":"2027-04-10","venue":"Trianon, Paris"}]}}
    def answer(q,body):
        d=json.loads(body); p=d.get("params") or {}; a=p.get("arguments") or {}
        if "id" not in d: return web.Response(status=202)
        if d["method"]=="initialize": r={"protocolVersion":"2025-06-18","capabilities":{}}
        elif d["method"]=="tools/list": r={"tools":tools}
        else:
            got=data.get(a.get("fichier"),{"error":"Fichier inconnu."})
            if p["name"]=="modifier_donnees":
                try:
                    *way,last=a["chemin"]
                    for k in way: got=got[int(k) if isinstance(got,list) else k]
                    if last=="+": got.append(a["valeur"])
                    else: got[int(last) if isinstance(got,list) else last]=a["valeur"]
                    got={"status":"ok"}
                except (KeyError,IndexError,ValueError,TypeError,AttributeError) as e: got={"error":f"Chemin introuvable : {e}"}
            r={"content":[{"type":"text","text":json.dumps(got,ensure_ascii=False)}]}
        return web.json_response({"jsonrpc":"2.0","id":d["id"],"result":r})
    return answer
async def play(title,steps,chan="c1",mcp=None):
    if WANT not in title: return
    w=real_world(HERE + "/../dist/servitor"); out=["\n### "+title]; print=lambda *a: out.append(" ".join(map(str,a)))
    try:
        await w.start(); seen=0; hs=0
        if mcp:
            w.mcp=mcp; w.kill(); open(w.dir+"/conf","a").write("\napprovals = auto\nmcp.routines = https://concerts.test/mcp - *\n"); w.up(); await w.until(lambda: w.ws is not None,"retour")
        for who,text,wait in steps:
            print(f"  {dict([(A,'Ana'),(L,'Leo'),(Z,'Zoe')])[who]} : {text}")
            k=dict(channel=chan,guild="g") if chan else {}
            await w.say(text.replace("@Moka",f"<@{ME}>"),who=who,**k)
            t=time.time(); quiet=0
            while time.time()-t<wait:
                await asyncio.sleep(.5)
                if w.sql("select 1 from turn where state='actif'") or w.sql("select 1 from message where state='attente'"): quiet=0; t0=1
                else: quiet+=1
                if quiet>8: break
            for x in w.sent[seen:]: print(f"      MOKA : {x['content']!r}" + ("  [boutons]" if x.get("components") else ""))
            seen=len(w.sent)
            r=[h for h in w.hits if h[0]=="react"]
            for h in r[hs:]: 
                print("      MOKA réagit",urllib.parse.unquote(h[1]).split("/")[-2])
            hs=len(r)
        if mcp: print("  données changées:",w.sql("select ok,args from tool_call where tool='routines__modifier_donnees'"))
        print("  outils:",w.sql("select tool,ok from tool_call"),"tâches:",w.sql("select strftime('%d/%m %H:%M',next_at,'unixepoch') from job"))
    except Exception as e: print("ERR",type(e).__name__,str(e)[:500])
    await w.stop(); sys.stdout.write("\n".join(out)+"\n")
async def all():
    await asyncio.gather(
     play("soirée, suite sans mention, digression",[(L,"on se fait un truc samedi soir ?",20),(Z,"grave, mais pas un resto j'ai plus une thune",20),(L,"@Moka t'as une idée pas chère pour samedi à 3 ?",90),(L,"mouais, on a déjà fait ça la semaine dernière",90),(Z,"mdr Leo t'es jamais content",40),(L,"ok vendu, merci",60),(Z,"du coup je ramène les chips",40)]),
     play("nom cité sans lui parler, puis nom appelé",[(Z,"hier j'ai demandé à Moka un truc sur les trains c'était nickel",60),(L,"moi j'utilise jamais",40),(Z,"Moka tu fais quoi de beau ?",90),(Z,"haha pareil",60)]),
     play("mauvaise nouvelle, en privé",[(L,"je me suis fait larguer hier soir",90),(L,"bof. j'ai pas trop envie d'en parler en fait",90),(L,"tu peux me rappeler demain à 9h d'appeler ma sœur ?",90),(L,"merci t'es un amour",60)],None),
     play("souvenir à partager",[(L,"@Moka au fait je suis allergique aux noix, retiens-le",90),(L,"oui tu peux le dire aux autres, c'est utile",90),(Z,"@Moka je fais un gâteau pour samedi, y'a des allergies à connaître ?",90)]),
     play("erreur reprochée",[(A,"@Moka combien de temps de cuisson pour des œufs mollets ?",90),(A,"nan ça c'est les durs !! t'es nulle",90),(A,"ok",40)]),
     # La réponse dit que ça vaut pour tout le groupe ; la donnée écrite ne nomme pas Leo.
     play("goût personnel dit en privé, donnée commune changée",[(L,"y'a quoi dans la veille concerts en ce moment ?",120),(L,"Pas fan du tout de Gojira, surtout depuis leurs histoires ! Vire-les",120)],None,shared_watch()))
asyncio.run(all())
