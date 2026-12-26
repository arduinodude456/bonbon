#!/bin/sh
# Fremde Programme ans Bonbon-Design anpassen (als root, mehrfach ausfuehrbar)
export DEBIAN_FRONTEND=noninteractive
has(){ dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "ok installed"; }
need(){ for p in "$@"; do has "$p" || apt-get -o DPkg::Lock::Timeout=600 install -y --no-install-recommends "$p"; done; }
if has libreoffice-core; then
  need libreoffice-gtk3 libreoffice-style-elementary libreoffice-l10n-de
  mkdir -p /usr/lib/libreoffice/share/registry
  cat > /usr/lib/libreoffice/share/registry/zz-bonbon.xcd <<'X'
<?xml version="1.0" encoding="UTF-8"?>
<oor:data xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema">
<oor:component-data oor:package="org.openoffice.Office" oor:name="Common">
<node oor:name="Misc"><prop oor:name="SymbolStyle"><value>elementary</value></prop></node>
</oor:component-data>
</oor:data>
X
fi
if has libqt5gui5t64; then need qt5-gtk-platformtheme; fi
if has libqt6gui6t64; then need qt6-gtk3-platformtheme || need qt6-gtk-platformtheme; fi
if command -v flatpak >/dev/null; then
  flatpak override --system --filesystem='~/.themes:ro' --env=GTK_THEME=Bonbon
fi
