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
for f in bonbon-invert bonbon-pkg bonbon-install bonbon-update; do install -m755 $S/session/$f $R/usr/local/bin/$f; done
# Zusatzpakete (auch beim Update auf schon installierten Systemen)
if [ -z "$R" ] && ! dpkg -s gir1.2-vte-2.91 >/dev/null 2>&1; then
  apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends gir1.2-vte-2.91
fi
