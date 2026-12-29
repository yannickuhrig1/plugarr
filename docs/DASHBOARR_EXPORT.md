# Export pour importation dans Dashboarr

PlugArr propose **Dashboarr** (open-source, Android & iOS — `RenzoBeux/Dashboarr`) dans « Configurer mon téléphone », disponible à la fin de l'assistant, dans le rapport HTML privé, dans le TUI et dans la page d'administration (`#mobile`).

## Utilisation

1. Choisir **Dashboarr** dans les fiches mobiles.
2. Choisir le réseau (**Réseau local** ou **À distance**). En mode distant, vous pouvez indiquer le **nom du Wi-Fi de la maison (SSID)** : Dashboarr basculera alors automatiquement sur les adresses locales lorsque le téléphone est sur ce Wi-Fi.
3. Cliquer sur **Télécharger pour Dashboarr** ou **Envoyer au téléphone (QR code)**.
4. Dans Dashboarr, ouvrir **Paramètres → Sauvegarde → Importer** (*Settings → Backup → Import*) et sélectionner le fichier `.json`.
   - Sauvegardez d'abord vos réglages Dashboarr si vous en avez déjà : l'import remplace la configuration existante.
5. Tester la connexion des services depuis le téléphone (avec Tailscale activé si vous utilisez le profil Tailscale).

## Applications prises en charge

| Service PlugArr | ID Dashboarr | Authentification |
| --- | --- | --- |
| Sonarr | `sonarr` | Clé API |
| Radarr | `radarr` | Clé API |
| Lidarr | `lidarr` | Clé API |
| Prowlarr | `prowlarr` | Clé API |
| Bazarr | `bazarr` | Clé API |
| Seerr | `overseerr` | Clé API |
| qBittorrent | `qbittorrent` | Utilisateur + mot de passe |
| Transmission | `transmission` | Utilisateur + mot de passe |
| SABnzbd | `sabnzbd` | Clé API |
| Autobrr | `autobrr` | Clé API |
| Jellyfin | `jellyfin` | Clé API |

## Format et sécurité

- Schéma de sauvegarde JSON Dashboarr **v22** (conforme à `store/config-schema.ts` de `RenzoBeux/Dashboarr`), migré automatiquement à l'import par les versions plus récentes de l'application (v65+).
- Le fichier contient vos clés API et mots de passe en clair : gardez-le privé et ne le partagez pas.
