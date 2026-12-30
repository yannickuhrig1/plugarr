#!/usr/bin/env bash
# PlugArr Proxmox VE Helper Script
# Cree un conteneur LXC Debian 12 non privilegie avec Docker et PlugArr preinstalles.
#
# Usage (sur l'hote Proxmox VE en root) :
#   CTID=250 RAM_MB=4096 CORES=4 DISK_GB=32 STORAGE=local-lvm BRIDGE=vmbr0 GPU_DRI=0 bash plugarr-lxc.sh
#
# Ce script ne modifie aucun conteneur existant.

set -euo pipefail

if ! command -v pveversion >/dev/null 2>&1 || ! command -v pct >/dev/null 2>&1; then
  echo "Erreur : ce script doit etre execute sur un hote Proxmox VE." >&2
  exit 1
fi

CTID="${CTID:-$(pvesh get /cluster/nextid)}"
HOSTNAME="${HOSTNAME:-plugarr}"
RAM_MB="${RAM_MB:-4096}"
CORES="${CORES:-2}"
DISK_GB="${DISK_GB:-32}"
STORAGE="${STORAGE:-local-lvm}"
TEMPLATE_STORAGE="${TEMPLATE_STORAGE:-local}"
BRIDGE="${BRIDGE:-vmbr0}"
GPU_DRI="${GPU_DRI:-0}"
PASSWORD="${PASSWORD:-}"

if pct status "$CTID" >/dev/null 2>&1; then
  echo "Erreur : le conteneur CTID $CTID existe deja." >&2
  exit 1
fi

echo "==> Recherche du template Debian 12..."
pveam update >/dev/null
TEMPLATE="$(pveam available --section system | awk '/debian-12-standard/ {print $2}' | sort -V | tail -n 1)"
if [[ -z "$TEMPLATE" ]]; then
  echo "Erreur : template Debian 12 introuvable." >&2
  exit 1
fi

if ! pveam list "$TEMPLATE_STORAGE" | grep -q "$TEMPLATE"; then
  echo "==> Telechargement de $TEMPLATE sur $TEMPLATE_STORAGE..."
  pveam download "$TEMPLATE_STORAGE" "$TEMPLATE"
fi

echo "==> Creation du LXC $CTID ($HOSTNAME)..."
CREATE_ARGS=(
  "$CTID" "${TEMPLATE_STORAGE}:vztmpl/${TEMPLATE}"
  --hostname "$HOSTNAME"
  --cores "$CORES"
  --memory "$RAM_MB"
  --swap 512
  --rootfs "${STORAGE}:${DISK_GB}"
  --net0 "name=eth0,bridge=${BRIDGE},ip=dhcp"
  --features "nesting=1,keyctl=1"
  --unprivileged 1
  --onboot 1
)
if [[ -n "$PASSWORD" ]]; then
  CREATE_ARGS+=(--password "$PASSWORD")
fi

pct create "${CREATE_ARGS[@]}"

if [[ "$GPU_DRI" == "1" && -d /dev/dri ]]; then
  echo "==> Activation du passthrough GPU (/dev/dri)..."
  CONF="/etc/pve/lxc/${CTID}.conf"
  {
    echo "lxc.cgroup2.devices.allow: c 226:* rwm"
    echo "lxc.mount.entry: /dev/dri dev/dri none bind,optional,create=dir"
  } >> "$CONF"
fi

echo "==> Demarrage du LXC $CTID..."
pct start "$CTID"
sleep 5

echo "==> Installation de Docker et PlugArr dans le LXC $CTID..."
pct exec "$CTID" -- bash -c '
  set -euo pipefail
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y curl ca-certificates git python3 python3-venv pipx
  curl -fsSL https://get.docker.com | sh
  pipx ensurepath
  pipx install git+https://github.com/yannickuhrig1/plugarr.git
'

echo ""
echo "OK : LXC $CTID ($HOSTNAME) pret !"
echo "Connectez-vous avec : pct enter $CTID"
echo "Puis lancez : plugarr"
