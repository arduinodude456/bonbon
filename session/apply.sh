#!/bin/sh
# Spielt die Oberflaeche ein (beim Bauen und beim Update). $1 = Quelle, $2 = Wurzel
set -e
S=$1; R=${2:-}
mkdir -p $R/opt/bonbon.neu $R/usr/share/themes/Bonbon/gtk-3.0
cp -r $S/shell $S/session $S/assets $S/theme $S/wm $R/opt/bonbon.neu/
rm -rf $R/opt/bonbon.neu/shell/__pycache__ $R/opt/bonbon
mv $R/opt/bonbon.neu $R/opt/bonbon
chmod -R a+rX $R/opt/bonbon
chmod 755 $R/opt/bonbon/wm/bonbonwm $R/opt/bonbon/session/start $R/opt/bonbon/session/greeter
# GTK3-Apps: vollstaendiges Grundthema plus Bonbon darueber
{ echo '@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained.css");'; cat $S/theme/gtk.css; } > $R/usr/share/themes/Bonbon/gtk-3.0/gtk.css
# GTK4-Apps: GTK-Grundthema plus Bonbon darueber
mkdir -p $R/usr/share/themes/Bonbon/gtk-4.0
{ echo '@import url("resource:///org/gtk/libgtk/theme/Default/Default-light.css");'; cat $S/theme/gtk.css; } > $R/usr/share/themes/Bonbon/gtk-4.0/gtk.css
for f in bonbon-invert bonbon-pkg bonbon-install bonbon-update bonbon-upgrade bonbon-users bonbon-net; do install -m755 $S/session/$f $R/usr/local/bin/$f; done
# Intranet-Firmware fuer den ESP32 (wird beim Bauen erzeugt)
if [ -f $S/esp32/intranet.bin ]; then mkdir -p $R/opt/bonbon/esp32; cp $S/esp32/intranet.bin $S/esp32/intranet/intranet.ino $R/opt/bonbon/esp32/; fi
# Eigener Mauszeiger
rm -rf $R/usr/share/icons/Bonbon; mkdir -p $R/usr/share/icons/Bonbon $R/usr/share/icons/default
cp -a $S/assets/cursors $R/usr/share/icons/Bonbon/cursors
printf '[Icon Theme]\nName=Bonbon\n' > $R/usr/share/icons/Bonbon/index.theme
printf '[Icon Theme]\nInherits=Bonbon\n' > $R/usr/share/icons/default/index.theme
# Eigener Browser als Standard fuer Webseiten
mkdir -p $R/usr/local/bin $R/usr/share/applications $R/etc/xdg
printf '#!/bin/sh\nexec /usr/bin/python3 /opt/bonbon/shell/browser.py "$@"\n' > $R/usr/local/bin/bonbon-web; chmod 755 $R/usr/local/bin/bonbon-web
T="text/html;x-scheme-handler/http;x-scheme-handler/https;"
printf '[Desktop Entry]\nType=Application\nName=Bonbon Web\nExec=bonbon-web %%U\nIcon=web-browser\nCategories=Network;WebBrowser;\nMimeType=%s\n' "$T" > $R/usr/share/applications/bonbon-web.desktop
printf '[Default Applications]\ntext/html=bonbon-web.desktop\nx-scheme-handler/http=bonbon-web.desktop\nx-scheme-handler/https=bonbon-web.desktop\n' > $R/etc/xdg/mimeapps.list
# Symbole: Papirus, aber mit pinken Ordnern (nur Verknuepfungen, braucht fast keinen Platz)
I=$R/usr/share/icons/Bonbon-Icons; rm -rf $I; dirs=""; sections=""
for z in 22 24 32 48 64; do
  mkdir -p $I/${z}x$z/places
  for f in $R/usr/share/icons/Papirus/${z}x$z/places/folder-pink*.svg $R/usr/share/icons/Papirus/${z}x$z/places/user-pink*.svg; do
    [ -e "$f" ] || continue
    n=$(basename "$f" | sed 's/-pink//'); ln -s "../../../Papirus/${z}x$z/places/$(basename "$f")" "$I/${z}x$z/places/$n"
  done
  dirs="$dirs${z}x$z/places,"; sections="$sections[${z}x$z/places]\nSize=$z\nContext=Places\nType=Fixed\n"
done
printf "[Icon Theme]\nName=Bonbon-Icons\nComment=Bonbon\nInherits=Papirus,hicolor\nDirectories=$dirs\n$sections" > $I/index.theme
# Python vorab uebersetzen, damit Programme schneller starten
python3 -m compileall -q $R/opt/bonbon/shell >/dev/null 2>&1 || true
# Browser & Co.: keine zweiten Fensterknoepfe, der Fenstermanager hat schon welche
for v in 3.0 4.0; do mkdir -p $R/etc/gtk-$v; printf '[Settings]\ngtk-decoration-layout=:\ngtk-cursor-theme-name=Bonbon\ngtk-font-name=Ubuntu 11\n' > $R/etc/gtk-$v/settings.ini; done
# Anmeldung, Profile, Laufwerke: auf installierten Systemen im Hintergrund,
# und bei jedem Start erneut, bis es geklappt hat (Internet noetig)
if [ -z "$R" ]; then
  rm -f /var/lib/bonbon-system-2   # Rechte bei jedem Update neu schreiben
  cat > /etc/systemd/system/bonbon-system.service <<U
[Unit]
Description=Bonbon Systemeinrichtung
After=network-online.target
Wants=network-online.target
ConditionPathExists=!/var/lib/bonbon-system-2
[Service]
Type=simple
ExecStart=/bin/sh /opt/bonbon/session/system.sh
Restart=on-failure
RestartSec=60
[Install]
WantedBy=multi-user.target
U
  systemctl daemon-reload
  systemctl enable bonbon-system.service
  systemctl start --no-block bonbon-system.service
  systemd-run --unit=bonbon-bootanim --collect sh /opt/bonbon/session/bootanim.sh
fi
