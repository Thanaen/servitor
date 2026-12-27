# Installer servitor

Guide pour un agent (Claude Code, Codex…) qui installe [servitor](https://servitor.thanaen.dev), un bot Discord pour un petit groupe, sur le serveur de la personne. Une personne peut aussi le suivre à la main.

## Règles pour l'agent

- **Ne demande jamais un jeton dans la conversation, et n'en lis jamais un.** La personne tape elle-même les deux secrets dans son terminal, à l'étape 6.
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

## 2. Vérifier l'accès au dépôt

Le dépôt est privé. Il faut un compte GitHub invité et le [CLI GitHub](https://cli.github.com), sur le serveur ou sur le poste de la personne.

```sh
gh auth status
gh release view -R Thanaen/servitor
```

Si la deuxième commande répond « not found », la personne n'a pas accès. Arrête-toi et dis-lui de demander une invitation à Thanaen.

## 3. Télécharger et vérifier

Sur le serveur, dans un dossier vide. Si `gh` n'est connecté que sur le poste de la personne, télécharge là-bas, puis copie les trois fichiers avec `scp`.

```sh
sudo apt-get update && sudo apt-get install -y minisign zstd
gh release download -R Thanaen/servitor -p 'derniere*' -p 'servitor-*-x86_64.tar.zst'
minisign -Vm derniere -P RWRxvT5UaZFd+nck3+03qhom2H98+z8LTxIVo5x8C9uOVVZur8pc2YJt
read -r version empreinte _ < derniere
echo "$empreinte  servitor-$version-x86_64.tar.zst" | sha256sum -c
```

Il faut lire `Signature and comment signature verified`, puis `OK`.

## 4. Installer

```sh
mkdir servitor && tar --zstd -xf "servitor-$version-x86_64.tar.zst" -C servitor
sudo servitor/deploy/install.sh
```

Compte quelques minutes, le temps de construire les images des conteneurs. La commande peut être relancée sans risque.

## 5. Créer le bot sur Discord

La personne le fait dans son navigateur, sur le [portail Discord](https://discord.com/developers/applications) :

1. Créer une application.
2. Dans « Installation », mettre « Install Link » sur « None ». Discord l'exige avant de rendre le bot privé.
3. Dans « Bot », activer « Message Content Intent » et désactiver « Public Bot ».
4. Ouvrir ce lien, avec l'identifiant de l'application à la place de `ID`, et choisir le serveur :

   ```text
   https://discord.com/oauth2/authorize?client_id=ID&scope=bot+applications.commands&permissions=309237763136
   ```

Demande ensuite à la personne son identifiant Discord : mode développeur, clic droit sur son nom, « Copier l'identifiant ». Ce n'est pas un secret. Écris-le dans `/etc/servitor/servitor.conf`, à la ligne `owner =`.

## 6. Ranger les deux secrets

**La personne lance ces commandes elle-même, dans son propre terminal.** Rien ne s'affiche quand elle colle.

```sh
claude setup-token                  # sur une machine qui a un navigateur
sudo servitor-secret claude_token
sudo servitor-secret discord_token
```

Le jeton Discord se trouve dans « Bot », bouton « Reset Token ».

## 7. Démarrer et vérifier

```sh
sudo systemctl start servitor-gateway
sudo servitor-doctor
```

Chaque ligne doit commencer par ✅. Juste après une installation, « pas de sauvegarde depuis deux jours » est normal : `sudo servitor-backup` en fait une tout de suite. Pour finir, la personne mentionne le bot sur Discord, et il répond.

## 8. Mises à jour automatiques, si la personne les veut

```sh
echo 'REPO=Thanaen/servitor' | sudo tee /etc/servitor/update.conf
sudo install -m 600 /dev/null /etc/servitor/update_token
```

La personne ouvre ensuite `/etc/servitor/update_token` avec `sudoedit` et y colle elle-même un jeton GitHub en lecture seule sur ce dépôt. Chaque nuit, la machine vérifie la signature, sauvegarde, met à jour, teste, et revient en arrière si la nouvelle version ne marche pas.
