# Installation sur Proxmox VE (LXC)

Le script [plugarr-lxc.sh](../scripts/proxmox/plugarr-lxc.sh) crée un conteneur LXC Debian 12 non privilégié avec Docker et PlugArr préinstallés.

## Utilisation rapide

Depuis le shell de votre hôte Proxmox VE (`root`) :

```bash
bash scripts/proxmox/plugarr-lxc.sh
```

Vous pouvez personnaliser les paramètres via des variables d'environnement :

| Variable | Défaut | Description |
|---|---|---|
| `CTID` | prochain ID libre | Identifiant numérique du conteneur |
| `HOSTNAME` | `plugarr` | Nom d'hôte |
| `RAM_MB` | `4096` | Mémoire vive (Mo) |
| `CORES` | `2` | Nombre de vCPU |
| `DISK_GB` | `32` | Taille du disque racine (Go) |
| `STORAGE` | `local-lvm` | Stockage Proxmox pour le rootfs |
| `TEMPLATE_STORAGE` | `local` | Stockage pour le template Debian 12 |
| `BRIDGE` | `vmbr0` | Pont réseau |
| `GPU_DRI` | `0` | Passer à `1` pour monter `/dev/dri` (Intel QuickSync / AMD VAAPI) |

Exemple avec passthrough GPU :

```bash
CTID=250 RAM_MB=6144 CORES=4 DISK_GB=40 GPU_DRI=1 bash scripts/proxmox/plugarr-lxc.sh
```

Une fois le conteneur créé :

```bash
pct enter 250
plugarr
```

## Remarques Community Scripts

Ce script sert de base prête à être soumise ou adaptée au catalogue communautaire Proxmox VE Helper-Scripts (validation réseau, stockage, permissions et passthrough GPU).
