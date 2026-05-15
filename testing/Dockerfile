# Cinnamon Desktop Test Environment with Modern Settings
# Maintainer: Natalie Spiva <natalie@acreetionos.org>
#
# Builds an Arch Linux container with Cinnamon desktop + our modern
# sidebar settings layout, accessible via web browser (noVNC) or VNC client.
#
# Build:  docker build -t cinnamon-modern .
# Run:    docker run -p 6080:6080 -p 5900:5900 cinnamon-modern
# Access: http://localhost:6080  (browser)  or  vnc://localhost:5900

FROM archlinux:latest

ENV CINNAMON_MODERN_SETTINGS=1
ENV DISPLAY=:0
ENVcontainer=docker

# Base system + Cinnamon + VNC stack
RUN pacman -Syu --noconfirm --needed \
    cinnamon \
    cinnamon-control-center \
    cinnamon-desktop \
    cinnamon-menus \
    cinnamon-screensaver \
    cinnamon-session \
    cinnamon-settings-daemon \
    cinnamon-translations \
    cjs \
    muffin \
    nemo \
    xapp \
    xdg-desktop-portal-xapp \
    python-gobject \
    python-setproctitle \
    python-xapp \
    accountsservice \
    caribou \
    blueberry \
    gnome-keyring \
    gnome-terminal \
    gstreamer \
    gst-plugins-base \
    gst-plugins-good \
    gvfs \
    lightdm \
    mesa \
    networkmanager \
    polkit \
    pulseaudio \
    xdg-user-dirs \
    xorg-server \
    xorg-xinit \
    xorg-xserver \
    tigervnc \
    novnc \
    python-numpy \
    websockify \
    git \
    curl \
    base-devel \
  && pacman -Scc --noconfirm

# Create test user
RUN useradd -m -G wheel,audio,video,input,network,power,storage -s /bin/bash cinnamon \
  && echo "cinnamon ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers.d/cinnamon \
  && echo "cinnamon:cinnamon" | chpasswd

# Set up VNC for the test user
USER cinnamon
WORKDIR /home/cinnamon

# VNC setup
RUN mkdir -p /home/cinnamon/.vnc \
  && echo "cinnamon" | vncpasswd -f > /home/cinnamon/.vnc/passwd \
  && chmod 600 /home/cinnamon/.vnc/passwd

# Copy our modern settings files into the cinnamon-settings directory
COPY --chown=cinnamon:cinnamon patches/cinnamon-settings.py /usr/share/cinnamon/cinnamon-settings/cinnamon-settings.py
COPY --chown=cinnamon:cinnamon patches/modern-settings.css /usr/share/cinnamon/cinnamon-settings/modern/modern-settings.css
COPY --chown=cinnamon:cinnamon patches/modern-settings.ui /usr/share/cinnamon/cinnamon-settings/modern/modern-settings.ui
COPY --chown=cinnamon:cinnamon shared/apt_compat.py /usr/share/cinnamon/cinnamon-settings/modern/apt_compat.py
COPY --chown=cinnamon:cinnamon shared/ubuntu_drivers_compat.py /usr/share/cinnamon/cinnamon-settings/modern/ubuntu_drivers_compat.py

# Update the cinnamon-settings wrapper to point to our patched version
RUN echo '#!/bin/sh' > /usr/bin/cinnamon-settings \
  && echo 'export CINNAMON_MODERN_SETTINGS=1' >> /usr/bin/cinnamon-settings \
  && echo 'exec python3 /usr/share/cinnamon/cinnamon-settings/cinnamon-settings.py "$@"' >> /usr/bin/cinnamon-settings \
  && chmod 755 /usr/bin/cinnamon-settings

# Copy startup script
COPY --chown=cinnamon:cinnamon start.sh /home/cinnamon/start.sh
RUN chmod +x /home/cinnamon/start.sh

# Configure VNC
RUN echo '#!/bin/sh' > /home/cinnamon/.vnc/xstartup \
  && echo 'export CINNAMON_MODERN_SETTINGS=1' >> /home/cinnamon/.vnc/xstartup \
  && echo 'unset SESSION_MANAGER' >> /home/cinnamon/.vnc/xstartup \
  && echo 'unset DBUS_SESSION_BUS_ADDRESS' >> /home/cinnamon/.vnc/xstartup \
  && echo 'exec cinnamon-session' >> /home/cinnamon/.vnc/xstartup \
  && chmod +x /home/cinnamon/.vnc/xstartup

# noVNC setup
RUN mkdir -p /home/cinnamon/.vnc

EXPOSE 5900 6080

CMD ["/home/cinnamon/start.sh"]