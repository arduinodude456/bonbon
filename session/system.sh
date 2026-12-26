#!/bin/sh
# Systemteil: Gruppen, Rechte, Anmeldebildschirm. $1 = Wurzel (leer = laufendes System)
# Mehrfach ausfuehrbar.
set -e
R=${1:-}
run(){ if [ -n "$R" ]; then chroot $R env DEBIAN_FRONTEND=noninteractive "$@"; else env DEBIAN_FRONTEND=noninteractive "$@"; fi; }
PKGS="lightdm gir1.2-lightdm-1 udisks2 gvfs-daemons gvfs-backends ntfs-3g gir1.2-vte-2.91 systemd-timesyncd python3-gi-cairo x11-xserver-utils gir1.2-webkit2-4.1 gir1.2-gtksource-4 esptool wget kiwix-tools iproute2 geany wmctrl fonts-noto-cjk"
if ! run dpkg -s $PKGS >/dev/null 2>&1; then
  run apt-get -o DPkg::Lock::Timeout=600 update
  run apt-get -o DPkg::Lock::Timeout=600 install -y --no-install-recommends $PKGS
fi
# Bisheriger Hauptbenutzer
main=$(run getent passwd 1000 | cut -d: -f1)
run groupadd -f bonbonuser; run groupadd -f bonbonadmin
if [ -n "$main" ]; then
  run gpasswd -a "$main" bonbonuser >/dev/null
  if [ -f $R/etc/sudoers.d/00-admin ]; then run gpasswd -a "$main" bonbonadmin >/dev/null; fi
fi
# Zugriff auf den USB-Anschluss des ESP32
for u in $(run getent group bonbonuser | cut -d: -f4 | tr , ' '); do run gpasswd -a "$u" dialout >/dev/null; done
cat > $R/etc/sudoers.d/bonbon-helpers <<S
%bonbonadmin ALL=(ALL:ALL) ALL
%bonbonuser ALL=(root) NOPASSWD: /usr/local/bin/bonbon-pkg, /usr/local/bin/bonbon-update, /usr/local/bin/bonbon-upgrade, /usr/local/bin/bonbon-net
S
chmod 440 $R/etc/sudoers.d/bonbon-helpers
rm -f $R/etc/sudoers.d/bonbon-store $R/etc/sudoers.d/bonbon-update $R/etc/sudoers.d/bonbon-upgrade
mkdir -p $R/etc/polkit-1/rules.d $R/etc/lightdm/lightdm.conf.d $R/usr/share/xgreeters $R/usr/share/xsessions $R/etc/X11
echo 'polkit.addRule(function(a,s){if(s.isInGroup("bonbonuser")&&(a.id.indexOf("org.freedesktop.NetworkManager.")==0||a.id.indexOf("org.freedesktop.timedate1.")==0))return polkit.Result.YES;});' > $R/etc/polkit-1/rules.d/50-bonbon.rules
printf '[Desktop Entry]\nName=Bonbon\nExec=sh /opt/bonbon/session/xinitrc\nType=Application\n' > $R/usr/share/xsessions/bonbon.desktop
printf '[Desktop Entry]\nName=Bonbon\nExec=/opt/bonbon/session/greeter\nType=Application\n' > $R/usr/share/xgreeters/bonbon-greeter.desktop
printf '[Seat:*]\ngreeter-session=bonbon-greeter\nuser-session=bonbon\nallow-guest=false\n' > $R/etc/lightdm/lightdm.conf.d/50-bonbon.conf
# Erst umschalten, wenn alles da ist
run dpkg -s lightdm gir1.2-lightdm-1 >/dev/null
echo /usr/sbin/lightdm > $R/etc/X11/default-display-manager
ln -sf /usr/lib/systemd/system/lightdm.service $R/etc/systemd/system/display-manager.service
rm -rf $R/etc/systemd/system/getty@tty1.service.d
if [ -n "$main" ]; then
  h=$R/home/$main; [ -f $h/.profile ] && sed -i '/exec startx/d' $h/.profile
fi
run sh /opt/bonbon/session/look.sh
touch $R/var/lib/bonbon-system-2
