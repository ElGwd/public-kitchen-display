#!/bin/bash
# Kitchen display installer for Raspberry Pi OS (64-bit, desktop). Run as your normal user:
#   bash install.sh
set -euo pipefail
[ "$EUID" -eq 0 ] && { echo "Run this as your normal user, not with sudo."; exit 1; }
cd "$(dirname "$0")"

echo "==> Installing packages"
sudo apt-get update
sudo apt-get install -y python3-flask python3-qrcode curl avahi-daemon \
  uxplay gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav playerctl fonts-noto-color-emoji
command -v chromium-browser >/dev/null || command -v chromium >/dev/null || sudo apt-get install -y chromium
# Widevine lets Chromium play Netflix, Prime, Disney+; optional, so a missing package doesn't stop the install
sudo apt-get install -y libwidevinecdm0 || echo "    (libwidevinecdm0 not available: paid streaming sites won't play)"

echo "==> Copying files to /opt/kitchen-display"
sudo mkdir -p /opt/kitchen-display
sudo cp -r app kiosk.sh /opt/kitchen-display/
sudo chmod -R a+rX /opt/kitchen-display   # the service runs as $USER, so it must be able to read the copy
sudo chmod +x /opt/kitchen-display/kiosk.sh
[ -f /etc/kitchen-display.conf ] || sudo cp kitchen-display.conf /etc/kitchen-display.conf
sudo install -m 755 kitchen /usr/local/bin/kitchen
sudo install -m 755 kitchen-update /usr/local/bin/kitchen-update
# allow exactly that update script without a password (for the phone page's "Update kitchen" button)
rule=$(mktemp)
echo "$USER ALL=(root) NOPASSWD: /usr/local/bin/kitchen-update" > "$rule"
sudo visudo -cf "$rule" >/dev/null   # never install a sudoers file that doesn't parse
sudo install -m 440 "$rule" /etc/sudoers.d/kitchen-update
rm -f "$rule"
mkdir -p "$HOME/.local/share/kitchen-display/recipes"
cp -n recipes/*.html "$HOME/.local/share/kitchen-display/recipes/"   # -n: keep cards you've edited on the Pi

echo "==> Setting up the link-receiver service"
sudo tee /etc/systemd/system/kitchen-display.service >/dev/null <<EOF
[Unit]
Description=Kitchen display link receiver
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
EnvironmentFile=-/etc/kitchen-display.conf
ExecStart=/usr/bin/python3 /opt/kitchen-display/app/app.py
AmbientCapabilities=CAP_NET_BIND_SERVICE
Restart=always

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable kitchen-display
sudo systemctl restart kitchen-display   # restart, not just start, so a re-run after git pull loads the new code

echo "==> Starting the kiosk at login"
mkdir -p "$HOME/.config/labwc"
touch "$HOME/.config/labwc/autostart"
grep -q kiosk.sh "$HOME/.config/labwc/autostart" || echo "/opt/kitchen-display/kiosk.sh &" >> "$HOME/.config/labwc/autostart"

echo "==> Desktop autologin on, screen blanking off"
sudo raspi-config nonint do_boot_behaviour B4
sudo raspi-config nonint do_blanking 1

echo
echo "Done. Reboot with:  sudo reboot"
echo "Then open http://$(hostname).local/ on your phone."
