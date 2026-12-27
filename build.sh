#!/bin/bash
# Baut bonbon.iso (als root, auf Ubuntu 24.04)
set -euo pipefail
SRC=$(cd "$(dirname "$0")" && pwd); W=${1:-/var/tmp/bonbonbuild}; R=$W/root; ISO=$W/iso
M=http://archive.ubuntu.com/ubuntu
mkdir -p $W
gcc -O2 -o $SRC/wm/bonbonwm $SRC/wm/bonbonwm.c $(pkg-config --cflags --libs x11 xft xext) -lm
[ -e $R/etc/os-release ] || debootstrap --variant=minbase noble $R $M
cat > $R/etc/apt/sources.list <<L
deb $M noble main universe restricted multiverse
deb $M noble-updates main universe restricted multiverse
deb http://security.ubuntu.com/ubuntu noble-security main universe restricted multiverse
L
# Ballast gar nicht erst entpacken (gilt auch bei spaeteren Updates): Rechenzentrums-Firmware, doppelte Symbole
mkdir -p $R/etc/dpkg/dpkg.cfg.d
{ for p in /lib /usr/lib; do echo "path-exclude=$p/firmware/mellanox/*"; echo "path-exclude=$p/firmware/mrvl/prestera/*"; done
  for p in Papirus-Dark Papirus-Light ePapirus ePapirus-Dark Papirus/22x22 Papirus/32x32 Papirus/64x64; do echo "path-exclude=/usr/share/icons/$p/*"; done
} > $R/etc/dpkg/dpkg.cfg.d/bonbon-schlank
printf 'Package: snapd\nPin: release *\nPin-Priority: -1\n' > $R/etc/apt/preferences.d/no-snap
printf '#!/bin/sh\nexit 101\n' > $R/usr/sbin/policy-rc.d; chmod +x $R/usr/sbin/policy-rc.d
[ -e /root/.ccr/ca-bundle.crt ] && env | grep -i _proxy= | sed 's/^/export /' > $W/proxy || : > $W/proxy
mount -t proc proc $R/proc; mount --rbind /sys $R/sys; mount --make-rslave $R/sys; mount --rbind /dev $R/dev; mount --make-rslave $R/dev
trap 'umount -R $R/proc $R/sys $R/dev 2>/dev/null || true' EXIT
cp /etc/resolv.conf $R/etc/resolv.conf
run(){ (. $W/proxy; chroot $R env DEBIAN_FRONTEND=noninteractive "$@"); }
run apt-get update
run apt-get install -y --no-install-recommends linux-image-generic linux-firmware intel-microcode amd64-microcode \
 systemd-sysv libpam-systemd dbus-user-session polkitd sudo kbd console-setup locales udev \
 live-boot live-boot-initramfs-tools initramfs-tools zstd systemd-zram-generator \
 grub-common grub2-common grub-pc-bin grub-efi-amd64-bin fdisk dosfstools e2fsprogs squashfs-tools \
 plymouth plymouth-themes systemd-timesyncd network-manager wpasupplicant wireless-regdb systemd-resolved ca-certificates \
 xserver-xorg xserver-xorg-video-all xserver-xorg-input-libinput xinit x11-xserver-utils x11-xkb-utils xcalib picom \
 libgl1-mesa-dri mesa-vulkan-drivers \
 pipewire pipewire-pulse wireplumber alsa-utils bluez libspa-0.2-bluetooth brightnessctl xinput \
 python3-gi python3-gi-cairo gir1.2-vte-2.91 gir1.2-gtk-3.0 gir1.2-wnck-3.0 libxft2 libglib2.0-bin librsvg2-common papirus-icon-theme fonts-ubuntu fonts-noto-color-emoji \
 lightdm gir1.2-lightdm-1 gir1.2-webkit2-4.1 gir1.2-gtksource-4 esptool wget kiwix-tools udisks2 gvfs gvfs-daemons gvfs-backends ntfs-3g xdg-utils shared-mime-info mpv  abiword flatpak xdg-desktop-portal-gtk
run apt-get clean
# Bonbon selbst
sh $SRC/session/apply.sh $SRC $R
run id bonbon 2>/dev/null || run useradd -U -m -s /bin/bash -G sudo,video,audio,netdev,plugdev,bluetooth bonbon
run passwd -d bonbon
sed -i '/^%sudo/s/^/#/' $R/etc/sudoers
echo 'bonbon ALL=(root) NOPASSWD: /usr/local/bin/bonbon-install' > $R/etc/sudoers.d/bonbon-live
chmod 440 $R/etc/sudoers.d/bonbon-live
sh $SRC/session/system.sh $R
# Nur auf dem Live-Stick: automatisch anmelden
printf '[Seat:*]\nautologin-user=bonbon\nautologin-user-timeout=0\n' > $R/etc/lightdm/lightdm.conf.d/60-live.conf
run chown -R bonbon:bonbon /home/bonbon
printf '[zram0]\nzram-size = ram / 2\n' > $R/etc/systemd/zram-generator.conf
printf 'network:\n  version: 2\n  renderer: NetworkManager\n' > $R/etc/netplan/01-nm.yaml 2>/dev/null || true
mkdir -p $R/etc/NetworkManager/conf.d; : > $R/etc/NetworkManager/conf.d/10-globally-managed-devices.conf
echo bonbon > $R/etc/hostname; printf '127.0.0.1 localhost bonbon\n' > $R/etc/hosts
echo 'de_DE.UTF-8 UTF-8' > $R/etc/locale.gen; run locale-gen; echo 'LANG=de_DE.UTF-8' > $R/etc/default/locale
ln -sf /usr/share/zoneinfo/Europe/Berlin $R/etc/localtime
sed -i 's/^ID=.*/ID=bonbon/; s/^ID_LIKE=.*/ID_LIKE="ubuntu debian"/; s/^NAME=.*/NAME="Bonbon"/; s/^PRETTY_NAME=.*/PRETTY_NAME="Bonbon 0.13.2"/' $R/usr/lib/os-release
# Umgekehrte Textkonsole + Boot-Menü
INV="vt.default_red=255,85,255,85,255,85,255,85,170,0,170,0,170,0,170,0 vt.default_grn=255,255,85,170,255,255,85,85,170,170,0,0,170,170,0,0 vt.default_blu=255,255,255,255,85,85,85,85,170,170,170,170,0,0,0,0"
cat > $R/etc/default/grub <<G
GRUB_DEFAULT=0
GRUB_TIMEOUT=2
GRUB_DISTRIBUTOR=Bonbon
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 $INV"
GRUB_DISABLE_OS_PROBER=true
GRUB_TERMINAL=console
G
printf '#!/bin/sh\necho "set color_normal=black/white"\necho "set color_highlight=white/black"\necho "set menu_color_normal=black/white"\necho "set menu_color_highlight=white/black"\n' > $R/etc/grub.d/06_bonbon; chmod +x $R/etc/grub.d/06_bonbon
run sh /opt/bonbon/session/bootanim.sh
rm $R/usr/sbin/policy-rc.d; ln -sf ../run/systemd/resolve/stub-resolv.conf $R/etc/resolv.conf
umount -R $R/proc $R/sys $R/dev
# Obergrenze: eine frische Installation darf nie groesser als 4 GB sein
SIZE=$(du -sxB1 $R | cut -f1); MAX=${BONBON_MAX:-3800000000}   # Rest bis 4 GB: Bootloader, erster Start
echo "Installierte Groesse: $SIZE von $MAX Byte"
[ "$SIZE" -le "$MAX" ] || { echo "FEHLER: Bonbon ist zu gross"; du -xsh $R/usr/lib/* $R/usr/share/* | sort -h | tail -15; exit 1; }
# ISO
rm -rf $ISO; mkdir -p $ISO/live $ISO/boot/grub
cp $(ls $R/boot/vmlinuz-* | tail -1) $ISO/live/vmlinuz
cp $(ls $R/boot/initrd.img-* | tail -1) $ISO/live/initrd
mksquashfs $R $ISO/live/filesystem.squashfs -comp zstd -noappend -quiet -no-progress
cat > $ISO/boot/grub/grub.cfg <<G
set timeout=5
set color_normal=black/white
set color_highlight=white/black
set menu_color_normal=black/white
set menu_color_highlight=white/black
menuentry "Bonbon starten / installieren" {
  linux /live/vmlinuz boot=live quiet splash loglevel=3 $INV
  initrd /live/initrd
}
menuentry "Bonbon (sicherer Grafikmodus)" {
  linux /live/vmlinuz boot=live nomodeset $INV
  initrd /live/initrd
}
G
grub-mkrescue -o $W/bonbon.iso $ISO -- -volid BONBON
ls -l $W/bonbon.iso
