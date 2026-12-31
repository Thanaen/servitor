# Installer servitor

Guide pour un agent (Claude Code, Codex…) qui installe [servitor](https://servitor.thanaen.dev), un bot Discord pour un petit groupe, sur le serveur de la personne. Une personne peut aussi le suivre à la main.

## Règles pour l'agent

- **Ne demande jamais un jeton dans la conversation, et n'en lis jamais un.** La personne tape elle-même les deux secrets dans son terminal, à l'étape 5.
- Montre les commandes `sudo` et attends un accord avant la première. L'installation ajoute des paquets, des utilisateurs et des services.
- Si une vérification échoue, arrête-toi et dis pourquoi. Ne contourne ni la signature ni l'empreinte.
- Demande à la personne si la machine sert déjà à autre chose. L'installation arrête et désactive les services `haproxy` et `squid` du système.

## 1. Vérifier la machine

Il faut :

- Ubuntu 24.04, Ubuntu 25.10 ou Debian 13, de préférence une machine réservée au bot ;
- un processeur x86_64 ;
- 2 Go de mémoire au moins, 4 Go si plusieurs personnes l'utilisent en même temps ;
- un accès `sudo` ;
- un abonnement Claude, pour le cerveau du bot.

```sh
. /etc/os-release; echo "$PRETTY_NAME"; uname -m; free -h; findmnt -no PROPAGATION /
```

La dernière ligne doit être `shared`. Sinon, l'installation s'arrêtera et dira quoi faire.

## 2. Télécharger et vérifier

Sur le serveur, dans un dossier vide :

```sh
sudo apt-get update && sudo apt-get install -y curl minisign zstd
(
set -e
url=https://source.tanstack.com/@Thanaen/servitor/releases/latest/download
curl -fLO "$url/derniere" -fLO "$url/derniere.minisig"
minisign -Vm derniere -P RWRxvT5UaZFd+nck3+03qhom2H98+z8LTxIVo5x8C9uOVVZur8pc2YJt
read -r version empreinte _ < derniere
curl -fLO "$url/servitor-$version-x86_64.tar.zst"
echo "$empreinte  servitor-$version-x86_64.tar.zst" | LC_ALL=C sha256sum -c
)
```

Il faut lire `Signature and comment signature verified`, puis `OK`. Le bloc s'arrête à la première erreur : dans ce cas, n'installe rien.

## 3. Installer

```sh
read -r version _ < derniere
mkdir -p servitor && tar --zstd -xf "servitor-$version-x86_64.tar.zst" -C servitor && sudo servitor/deploy/install.sh < /dev/null
```

Dans le même dossier. Compte quelques minutes, le temps de construire les images des conteneurs. La commande peut être relancée sans risque. Garde `< /dev/null` : la seule question de l'installation est pour la personne, à l'étape 8.

## 4. Créer le bot sur Discord

La personne le fait dans son navigateur, sur le [portail Discord](https://discord.com/developers/applications) :

1. Créer une application.
2. Dans « Installation », mettre « Install Link » sur « None ». Discord l'exige avant de rendre le bot privé.
3. Dans « Bot », activer « Message Content Intent » et désactiver « Public Bot ».
4. Ouvrir ce lien, avec l'identifiant de l'application à la place de `ID`, et choisir le serveur :

   ```text
   https://discord.com/oauth2/authorize?client_id=ID&scope=bot+applications.commands&permissions=309237763136
   ```

Demande ensuite à la personne son identifiant Discord : mode développeur, clic droit sur son nom, « Copier l'identifiant ». Ce n'est pas un secret. Écris-le dans `/etc/servitor/servitor.conf`, à la ligne `owner =`. Dans le même fichier, règle `tz =` si la personne ne vit pas à l'heure de Paris.

## 5. Ranger les deux secrets

**La personne lance ces commandes elle-même, dans son propre terminal.** Rien ne s'affiche quand elle colle.

```sh
claude setup-token                  # sur une machine qui a un navigateur
sudo servitor-secret claude_token
sudo servitor-secret discord_token
```

Le jeton Discord se trouve dans « Bot », bouton « Reset Token ».

## 6. Démarrer et vérifier

```sh
sudo systemctl start servitor-gateway
sudo servitor-doctor
```

Aucune ligne ne doit commencer par ❌. Les lignes « Version », `-` et `➖` ne sont que des informations. Juste après une installation, « pas de sauvegarde depuis deux jours » est normal : `sudo servitor-backup` en fait une tout de suite. Pour finir, la personne mentionne le bot sur Discord, et il répond.

## 7. Mises à jour automatiques, si la personne les veut

```sh
echo 'REPO=Thanaen/servitor' | sudo tee /etc/servitor/update.conf
```

Chaque nuit, la machine vérifie la signature, sauvegarde, met à jour, teste, et revient en arrière si la nouvelle version ne marche pas.

## 8. Rapport technique, si la personne le veut

Montre-lui le texte ci-dessous en entier, demande-lui de choisir, et attends sa réponse. Ne réponds pas à sa place, et ne déduis pas son accord d'une demande comme « installe tout ».

> **Aider à améliorer servitor ?**
>
> Une fois par semaine, cette machine peut envoyer un rapport technique au projet : la version du bot, la taille de sa base en trois classes et des mesures de performance arrondies (temps de réponse, part du cache, taux d'échec, taille des requêtes, mémoire, processeur, coupures). Il ne contient ni message, ni nom, ni identifiant.
>
> Vercel, qui le reçoit, voit ton adresse IP pendant l'envoi. Elle n'est ni dans le rapport, ni transmise à PostHog, qui garde le rapport.
>
> C'est facultatif et tu peux changer d'avis. Détails, dont la durée de conservation : https://servitor.thanaen.dev/telemetrie
>
> Envoyer ce rapport ?

Si elle dit oui clairement :

```sh
sudo servitor-telemetry on
```

Sinon, ne fais rien : rien ne part.
