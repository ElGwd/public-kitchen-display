#!/bin/bash
# Home Assistant (Docker) on the kitchen Pi. Run as your normal user:  bash install-ha.sh
# Re-run it to upgrade HA. All of HA's setup lives in ~/homeassistant: to move HA later, make a backup in
# Settings → System → Backups (or copy that folder) and restore it on the new machine.
set -euo pipefail
[ "$EUID" -eq 0 ] && { echo "Run this as your normal user, not with sudo."; exit 1; }
cd "$(dirname "$0")"
image=ghcr.io/home-assistant/home-assistant:stable
conf=$HOME/homeassistant/configuration.yaml

echo "==> Installing Docker"
command -v docker >/dev/null || { sudo apt-get update; sudo apt-get install -y docker.io; }  # the signed Debian package, not a script from the web

echo "==> Starting Home Assistant"
mkdir -p "$HOME/homeassistant"
sudo docker pull "$image"   # pull before removing the old one, so a failed download leaves HA running
sudo docker rm -f homeassistant 2>/dev/null || true
# host network so HA can discover devices on the LAN; it uses port 8123, the kitchen app keeps port 80
sudo docker run -d --name homeassistant --restart=unless-stopped --privileged --network=host \
  -e TZ="$(timedatectl show -p Timezone --value)" \
  -v "$HOME/homeassistant:/config" -v /run/dbus:/run/dbus:ro \
  "$image"

echo "==> Adding the kitchen package (ha/*.yaml: NFC cat tags)"
for _ in $(seq 60); do [ -f "$conf" ] && break; sleep 2; done   # HA writes its default config on first start
mkdir -p "$HOME/homeassistant/packages"
# the package sends the kitchen's key, so it must be in HA's secrets before the package is loaded
grep -qs '^kitchen_key:' "$HOME/homeassistant/secrets.yaml" ||
  printf '
kitchen_key: "%s"
' "$(cat "$HOME/.local/share/kitchen-display/master_key")" |
    sudo tee -a "$HOME/homeassistant/secrets.yaml" >/dev/null
cp ha/*.yaml "$HOME/homeassistant/packages/"
grep -q 'include_dir_named packages' "$conf" ||
  printf '\nhomeassistant:\n  packages: !include_dir_named packages\n' | sudo tee -a "$conf" >/dev/null
sudo docker restart homeassistant >/dev/null

echo "==> Linking the kitchen shopping list to HA's Shopping list"
grep -q '^HA_URL=' /etc/kitchen-display.conf || echo 'HA_URL=http://localhost:8123' | sudo tee -a /etc/kitchen-display.conf >/dev/null
sudo systemctl restart kitchen-display

echo
echo "Done. In a minute or two open http://$(hostname).local:8123/ to create your Home Assistant account."
