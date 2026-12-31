<h1><a href="https://servitor.thanaen.dev"><img src="brand/logo.svg" alt="servitor" width="360"></a></h1>

Un bot Discord pour un petit groupe de confiance, écrit en [Blood](https://github.com/anomalyco/blood). Il discute, se souvient, lance des automatisations, lit le web, travaille dans son propre conteneur et se met à jour seul. Son cerveau est le CLI Claude, avec un abonnement.

Il lui faut une machine Ubuntu 24.04, 25.10 ou Debian 13, de préférence à lui seul, avec 2 Go de mémoire au moins, 4 Go si plusieurs personnes l'utilisent en même temps.

## Installer

Avec un agent comme Claude Code, colle : « Installe servitor sur mon serveur en suivant https://servitor.thanaen.dev/installer.md ». Ou à la main :

1. Crée une application sur le [portail Discord](https://discord.com/developers/applications). Dans « Installation », mets « Install Link » sur « None ». Dans « Bot », active « Message Content Intent » et désactive « Public Bot », pour que toi seul puisses l'inviter. Invite-le avec ce lien, où `ID` est l'identifiant de l'application : `https://discord.com/oauth2/authorize?client_id=ID&scope=bot+applications.commands&permissions=309237763136`.
2. Sur la machine, décompresse l'archive de la [dernière version](https://source.tanstack.com/@Thanaen/servitor/releases), puis lance :

   ```sh
   sudo deploy/install.sh
   ```

3. Mets ton identifiant Discord dans `owner`, dans `/etc/servitor/servitor.conf`. `lang = en` fait parler le bot en anglais.
4. Range les deux secrets. Rien ne s'affiche quand tu les colles.

   ```sh
   claude setup-token                  # sur n'importe quelle machine où tu as un navigateur
   sudo servitor-secret claude_token
   sudo servitor-secret discord_token
   sudo systemctl start servitor-gateway
   ```

5. Vérifie :

   ```sh
   sudo servitor-doctor
   ```

## S'en servir

Le bot répond en message privé aux membres des serveurs qu'il sert, quand on le mentionne, quand on commence par son nom, quand on lui répond, et dans les fils qu'il a ouverts. Juste après un échange, il suit la conversation sans nouvelle mention, et il se tait si on ne lui parle plus. Il voit les réactions sur ses messages et répond parfois par un emoji. `/mode-libre` le laisse intervenir partout dans un salon. Écrire pendant qu'il travaille corrige sa tâche en cours ; `stop` l'arrête.

| Commande | Effet |
|---|---|
| `/memoire`, `/oublier`, `/partager` | Voir, effacer ou partager un souvenir. Un souvenir est privé : il reste dans la conversation où il est né. Si les autres gagneraient à le savoir, le bot le demande simplement à la personne, et un modèle vérifie qu'elle a dit oui. |
| `/taches`, `/supprimer-tache` | Voir ou supprimer les automatisations |
| `/savoir-faire` | Lancer soi-même une procédure que le bot a écrite |
| `/chut`, `/mode-libre`, `/personnalite`, `/fuseau` | Régler le bot dans ce lieu |
| `/effacer-historique`, `/confidentialite` | Effacer sa copie de la conversation, savoir ce qu'il garde |
| `/etat` | Voir si tout va bien et le quota restant |
| `/autorisations` | Voir et retirer les accords durables : domaines, sites, services (propriétaire) |

Chacun voit les commandes dans la langue de son Discord, en français ou en anglais (`/memory`, `/tasks`, `/status`…), et reçoit la réponse dans cette langue. Les avis, les demandes d'accord et les boutons suivent `lang`, puisque tout le monde les lit.

## Exploiter

| Besoin | Commande |
|---|---|
| Vérifier chaque partie | `sudo servitor-doctor` |
| Changer un secret | `sudo servitor-secret <nom>` |
| Sauvegarder maintenant | `sudo servitor-backup` (une copie part chaque nuit, 14 jours gardés dans `/var/backups/servitor` ; si elle échoue, il te prévient, puis une fois par semaine tant que ça dure) |
| Revenir à une sauvegarde | `sudo servitor-restore <fichier>` : ce qui a été effacé depuis reste effacé, les nouveaux messages sont gardés, rien n'est renvoyé |
| Mettre à jour maintenant | `sudo servitor-update` |
| Voir, accepter ou arrêter le rapport technique | `sudo servitor-telemetry show`, `on` ou `off` |
| Reprendre un profil Hermes | `sudo servitor-import --help` |
| Lire le journal | `journalctl -u servitor-gateway` |

**Mises à jour.** Écris `REPO=Thanaen/servitor` dans `/etc/servitor/update.conf`. Pour une copie dans un dépôt privé, sur TanStack Source, mets un jeton en lecture seule dans `/etc/servitor/update_token` (droits 600). Chaque nuit, la machine vérifie la signature, attend que le bot soit libre, sauvegarde, bascule, puis teste Discord, Claude et les conteneurs. Une version qui échoue est annulée et n'est plus retentée. Il ne dit rien quand tout s'est bien passé. Il te prévient d'un retour en arrière, ou après deux nuits sans pouvoir se mettre à jour.

**Accords.** Par défaut (`approvals = auto` dans `/etc/servitor/servitor.conf`), un modèle relit chaque action sensible et ne retient que celles qui sont dangereuses : le bot tient seul ses souvenirs, ses données et ses routines, et peut les corriger de sa propre initiative. Une action retenue passe par les boutons, avec la raison ; une page web, ou un texte à garder après une lecture, est simplement refusé. Un modèle peut se tromper : écris `demander` si une erreur coûterait cher. Une installation faite avant ce choix garde son réglage.

**Alerte externe.** Range l'adresse d'un contrôle de type healthchecks.io avec `sudo servitor-secret alert_url`. Le bot la contacte chaque minute tant que tout va bien ; le silence déclenche l'alerte.

**Services MCP.** Une ligne par service dans `servitor.conf`, avec la liste des outils permis. Avec `approvals = demander`, chaque lieu demande ton accord au premier usage. Le mot `proprietaire` avant les outils te réserve le service.

**Rapport technique.** Une fois par semaine, la machine peut envoyer au projet la version du bot, la taille de sa base en trois classes et des mesures de performance arrondies. Il n'y a ni message, ni nom, ni identifiant. Rien ne part tant que tu n'as pas dit oui : l'installation pose la question une seule fois, une mise à jour jamais. Sur une machine déjà installée, la première fois : `sudo /opt/servitor/current/deploy/servitor-telemetry on`. [Ce qui part, qui le reçoit et pour combien de temps](https://servitor.thanaen.dev/telemetrie).

**S'il ne peut pas répondre.** Une panne passagère est réessayée sans bruit. Quand l'abonnement est épuisé, il le dit une fois, garde les messages et y répond à son retour. Les automatisations attendent.

**Souvenirs.** Une heure après la fin d'une conversation, le petit modèle range ce que le bot vient de noter. Il a toujours sous les yeux les quelques souvenirs qui changent ses réponses sans qu'on en parle, comme une allergie ou un surnom. Des autres, il voit la liste des sujets, et les cinq au plus que le message rappelle. Il ouvre le reste au besoin. Une façon de faire devient un savoir-faire. Quand un souvenir en répète ou en remplace un autre, un seul sert, et l'autre reste visible avec `/memoire`. Effacer celui qui sert efface les deux.

**Signalements.** Le bot signale lui-même ce qui le gêne et relit chaque jour ses conversations pour trouver ce qu'il a raté. Avec `repo` et `reports = auto`, chaque problème devient une issue sur un dépôt privé, sans nom ni citation. Quand tu fermes l'issue, il apprend que c'est corrigé.

## Ce que l'agent ne peut pas faire

| Partie | Utilisateur | Détient | Ne peut pas |
|---|---|---|---|
| `gateway` | `servitor` | Jeton Discord, clés des services, base | Lancer un programme, sortir sans passer par HAProxy |
| `brain` | `servitor-brain` | Jeton Claude | Lire la base ou les autres secrets, atteindre les conteneurs |
| `hands` | `servitor-hands` | Rien | Lire un secret, la base, ou parler au cerveau |
| conteneurs | root dans le conteneur seulement | Les fichiers du lieu | Joindre la machine, le réseau local, un autre lieu ou un site que tu n'as pas ouvert |

Une adresse que personne n'a écrite ni affichée est relue par un modèle avant d'être ouverte, ou demande un accord avec `approvals = demander`. L'accord porte sur l'action exacte, montrée en entier : une demande trop longue pour tenir dans un message est refusée. Réécrire, relancer ou répéter une automatisation demande le même accord que la créer. Un domaine ouvert l'est pour les conteneurs de tous les lieux.

**Limite connue.** Le navigateur ouvre toute adresse publique, et un clic peut envoyer des données à la page déjà ouverte.

## Développer

Le code est dans `src/`, l'installation dans `deploy/`, le logo dans `brand/`, le site dans `site/` (Vercel le met en ligne quand un commit de `main` y touche). Les scripts de `tools/` compilent et testent dans une machine Linux depuis Windows.

```sh
blood check --all-errors && tools/lint.sh && blood test    # le code. `tools/lint.sh --accepter` garde une remarque relue
tools/pack.sh                             # l'archive d'une version, dans dist/
python3 tests/e2e/run.py dist/servitor    # scénarios avec un faux Discord et un faux Claude
python3 tests/telemetrie.py dist/servitor # le rapport technique : ce qui part, et quand rien ne part
sudo python3 tests/cache.py               # sur une machine installée : ce que le cache de Claude relit à chaque tour
sudo python3 tests/souvenirs.py           # de même : les souvenirs utiles et inutiles que chaque message met sous ses yeux
tests/juge.py <hôte ssh>                  # le vrai juge face à des cas étiquetés, sur une machine installée
sudo tests/securite.sh                    # isolation, sur une machine installée
sudo python3 tests/accord.py              # la question sur le rapport technique, sur une machine installée
sudo tests/majs.sh                        # mises à jour, retour arrière, restauration
sudo tests/sauvegarde.sh                  # la sauvegarde face à un bot qui écrit, un disque plein, une coupure ; sans rien installer
```

Chaque nuit, si `main` a changé et que sa CI est verte, TanStack Source publie une version, que les machines installent vers 5 h. Son numéro est `majeur.mineur` de `package.blood`, puis le nombre de commits : seul un changement de `majeur.mineur` se fait à la main, par une PR. Pour publier tout de suite : `src workflow run release.ts`. GitHub n'est qu'une copie en lecture seule, tenue par `.source/workflows/miroir.ts`.

La clé qui signe les versions est chez Vercel, dans un petit service, `signature/`. Il ne signe que pour la publication de `main`, et ne donne jamais la clé. Il se déploie à la main : `cd signature && vercel deploy --prod`. C'est un choix assumé : qui fait entrer du code dans `main` peut installer ce qu'il veut sur les machines. Ce qui protège les machines, ce sont donc les règles de `main` : une PR et une CI verte. La signature protège du reste : une version ou un fichier remplacés sans passer par `main`. Si la clé fuit, change `MINISIGN_KEY` dans le projet Vercel `servitor-signature` et redéploie-le, puis mets une nouvelle clé publique dans `deploy/update.pub` et, à la main, dans `/etc/servitor/update.pub` sur chaque machine.

Un problème ou une idée ? [Ouvre une issue](https://source.tanstack.com/@Thanaen/servitor/issues/new). Les PR sont réservées aux collaborateurs : voir [CONTRIBUTING.md](CONTRIBUTING.md). Une faille se signale en privé : voir [SECURITY.md](SECURITY.md).

## Licence

[MIT](LICENSE). Les polices du site, Anton et Martian Mono, sont sous licence OFL : leurs textes sont dans `site/assets/`.
