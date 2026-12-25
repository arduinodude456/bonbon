#!/bin/sh
# Spielt die Oberflaeche ein (beim Bauen und beim Update). $1 = Quelle, $2 = Wurzel
set -e
S=$1; R=${2:-}
mkdir -p $R/opt/bonbon.neu $R/usr/share/themes/Bonbon/gtk-3.0
cp -r $S/shell $S/session $S/assets $S/theme $S/wm $R/opt/bonbon.neu/
rm -rf $R/opt/bonbon.neu/shell/__pycache__ $R/opt/bonbon
mv $R/opt/bonbon.neu $R/opt/bonbon
chmod 755 $R/opt/bonbon $R/opt/bonbon/wm/bonbonwm $R/opt/bonbon/session/start
cp $S/theme/gtk.css $R/usr/share/themes/Bonbon/gtk-3.0/gtk.css
for f in bonbon-invert bonbon-pkg bonbon-install bonbon-update bonbon-upgrade; do install -m755 $S/session/$f $R/usr/local/bin/$f; done
# Browser & Co.: keine zweiten Fensterknoepfe, der Fenstermanager hat schon welche
for v in 3.0 4.0; do mkdir -p $R/etc/gtk-$v; printf '[Settings]\ngtk-decoration-layout=:\ngtk-font-name=Ubuntu 11\n' > $R/etc/gtk-$v/settings.ini; done
# Update-Verwaltung darf ihren Helfer starten (auf installierten Systemen)
if [ -z "$R" ] && [ -f /etc/sudoers.d/bonbon-update ]; then
  echo "$(cut -d' ' -f1 /etc/sudoers.d/bonbon-update) ALL=(root) NOPASSWD: /usr/local/bin/bonbon-upgrade" > /etc/sudoers.d/bonbon-upgrade
  chmod 440 /etc/sudoers.d/bonbon-upgrade
fi
# Zusatzpakete (auch beim Update auf schon installierten Systemen)
if [ -z "$R" ] && ! { dpkg -s gir1.2-vte-2.91 && dpkg -s systemd-timesyncd; } >/dev/null 2>&1; then
  apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends gir1.2-vte-2.91 systemd-timesyncd
fi
# Bootanimation: beim Update im Hintergrund, damit der Knopf nicht abbricht
if [ -z "$R" ]; then
  systemd-run --unit=bonbon-bootanim --collect sh /opt/bonbon/session/bootanim.sh
fi
