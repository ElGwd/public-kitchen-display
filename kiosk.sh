#!/bin/bash
# Started at desktop login. Runs the AirPlay receiver and the full-screen browser,
# restarting any of them if it exits.
[ -f /etc/kitchen-display.conf ] && . /etc/kitchen-display.conf
PORT=${KITCHEN_PORT:-80}
PROFILE="$HOME/.config/kitchen-chromium"
CHROMIUM=$(command -v chromium-browser || command -v chromium)

# Wait for the link-receiver app to be up
for _ in $(seq 30); do curl -sf "http://localhost:$PORT/home" >/dev/null && break; sleep 1; done

(while true; do uxplay -n "${UXPLAY_NAME:-Kitchen}" ${UXPLAY_OPTS:--fs -nh}; sleep 3; done) &

while true; do
  # Stop the "Chromium didn't shut down correctly" bar after a power cut
  sed -i 's/"exited_cleanly":false/"exited_cleanly":true/; s/"exit_type":"[^"]*"/"exit_type":"Normal"/' \
    "$PROFILE/Default/Preferences" 2>/dev/null
  "$CHROMIUM" --kiosk --ozone-platform=wayland --password-store=basic --noerrdialogs --disable-infobars --no-first-run --no-default-browser-check \
    --disable-session-crashed-bubble --disable-features=Translate,DisableLoadExtensionCommandLineSwitch \
    --load-extension=/opt/kitchen-display/app/home-button \
    --autoplay-policy=no-user-gesture-required \
    --force-device-scale-factor="${ZOOM:-1.25}" \
    --remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 \
    --user-data-dir="$PROFILE" \
    "http://localhost:$PORT/home"
  sleep 2
done
