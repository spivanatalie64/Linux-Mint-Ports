#!/bin/bash
# Cinnamon Modern Settings Test Environment Startup
# Maintainer: Natalie Spiva <natalie@acreetionos.org>

set -e

export DISPLAY=:0
export CINNAMON_MODERN_SETTINGS=1

# Clean up any existing VNC sessions
rm -f /tmp/.X0-lock /tmp/.X11-unix/X0 2>/dev/null || true
vncserver -kill :0 2>/dev/null || true

# Kill any lingering processes
killall Xvnc 2>/dev/null || true
killall websockify 2>/dev/null || true

sleep 1

# Start VNC server
vncserver :0 \
  -geometry 1280x800 \
  -depth 24 \
  -localhost no \
  -fg &
VNC_PID=$!

# Wait for VNC to start
for i in $(seq 1 30); do
  if [ -S /tmp/.X11-unix/X0 ]; then
    echo "VNC server started on display :0"
    break
  fi
  sleep 1
done

# Start noVNC/websockify for browser access
websockify --web=/usr/share/novnc/ 6080 localhost:5900 &
NOVNC_PID=$!

echo "==========================================="
echo " Cinnamon Modern Settings Test Environment "
echo "==========================================="
echo ""
echo "  VNC:        vnc://localhost:5900"
echo "  Browser:    http://localhost:6080/vnc.html"
echo "  Password:   cinnamon"
echo ""
echo "  Modern Settings: ENABLED (CINNAMON_MODERN_SETTINGS=1)"
echo ""
echo "  To disable modern layout and use classic icon grid:"
echo "    Set CINNAMON_MODERN_SETTINGS=0 and restart"
echo ""
echo "  Press Ctrl+C to stop"
echo "==========================================="

# Wait for processes
wait