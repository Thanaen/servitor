"""Plays group talks with the real model against the fake Discord, to read how the bot sounds. Root, on a machine with servitor installed."""
import asyncio, os, sys, urllib.parse
WANT = sys.argv[1] if sys.argv[1:] else ""
sys.argv=["run.py","/home/dev/servitor/dist/servitor"]
src=open("/home/dev/servitor/tests/e2e/run.py").read().replace("asyncio.run(main())","").replace("os.path.dirname(os.path.abspath(__file__))",'"/home/dev/servitor/tests/e2e"')
src=src.replace('HERE + ":" + os.environ["PATH"]','"/opt/servitor/claude/current:" + os.environ["PATH"]').replace('"-E", "PATH"','"-E", "PATH", "-E", "CLAUDE_CODE_OAUTH_TOKEN", "-E", "HOME", "-E", "DISABLE_AUTOUPDATER"')
src=src.replace('{"1": "Ana", "2": "Leo"}','{"1": "Ana", "2": "Leo", "3": "Zoe"}')
os.environ["CLAUDE_CODE_OAUTH_TOKEN"]=open("/etc/servitor/claude_token").read().strip(); os.environ["HOME"]="/tmp"; os.environ["DISABLE_AUTOUPDATER"]="1"
exec(compile(src,"run.py","exec"))
A,L,Z="1","2","3"
async def play(title,steps,chan="c1"):
    if WANT not in title: return
    w=World(); out=["\n### "+title]; print=lambda *a: out.append(" ".join(map(str,a)))
    try:
        await w.start(); seen=0; hs=0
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
        print("  outils:",w.sql("select tool,ok from tool_call"),"tâches:",w.sql("select strftime('%d/%m %H:%M',next_at,'unixepoch') from job"))
    except Exception as e: print("ERR",type(e).__name__,str(e)[:500])
    await w.stop(); sys.stdout.write("\n".join(out)+"\n")
async def all():
    await asyncio.gather(
     play("soirée, suite sans mention, digression",[(L,"on se fait un truc samedi soir ?",20),(Z,"grave, mais pas un resto j'ai plus une thune",20),(L,"@Moka t'as une idée pas chère pour samedi à 3 ?",90),(L,"mouais, on a déjà fait ça la semaine dernière",90),(Z,"mdr Leo t'es jamais content",40),(L,"ok vendu, merci",60),(Z,"du coup je ramène les chips",40)]),
     play("nom cité sans lui parler, puis nom appelé",[(Z,"hier j'ai demandé à Moka un truc sur les trains c'était nickel",60),(L,"moi j'utilise jamais",40),(Z,"Moka tu fais quoi de beau ?",90),(Z,"haha pareil",60)]),
     play("mauvaise nouvelle, en privé",[(L,"je me suis fait larguer hier soir",90),(L,"bof. j'ai pas trop envie d'en parler en fait",90),(L,"tu peux me rappeler demain à 9h d'appeler ma sœur ?",90),(L,"merci t'es un amour",60)],None),
     play("souvenir à partager",[(L,"@Moka au fait je suis allergique aux noix, retiens-le",90),(L,"oui tu peux le dire aux autres, c'est utile",90),(Z,"@Moka je fais un gâteau pour samedi, y'a des allergies à connaître ?",90)]),
     play("erreur reprochée",[(A,"@Moka combien de temps de cuisson pour des œufs mollets ?",90),(A,"nan ça c'est les durs !! t'es nulle",90),(A,"ok",40)]))
asyncio.run(all())
