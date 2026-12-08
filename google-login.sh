#!/bin/bash
# Sign the kitchen screen's browser in to a site, so links sent there open signed in.
# Run on the Pi (needs a keyboard and mouse, or VNC):
#   bash ~/kitchen-display/google-login.sh                      Google (e.g. YouTube Premium, for no ads)
#   bash ~/kitchen-display/google-login.sh https://netflix.com  any other site
# It closes the kiosk, opens a normal window with the kiosk's profile, and brings the kiosk back when you close it.
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
export WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}   # so it also works when run over SSH
CHROMIUM=$(command -v chromium-browser || command -v chromium)

pkill -f kiosk.sh; pkill -x uxplay; pkill -f chromium   # kiosk.sh restarts these otherwise
sleep 2
echo "Sign in, check the site works, then close the window."
"$CHROMIUM" --ozone-platform=wayland --user-data-dir="$HOME/.config/kitchen-chromium" "${1:-https://accounts.google.com}"
nohup /opt/kitchen-display/kiosk.sh >/dev/null 2>&1 &
echo "Kiosk restarted."
