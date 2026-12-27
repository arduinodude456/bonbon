#!/bin/sh
# Bootanimation einrichten (als root, im fertigen System oder beim Bauen)
set -e
export DEBIAN_FRONTEND=noninteractive
if ! [ -e /usr/lib/x86_64-linux-gnu/plymouth/script.so ]; then
  apt-get update; apt-get install -y --no-install-recommends plymouth plymouth-themes
fi
T=/usr/share/plymouth/themes/bonbon
mkdir -p $T; cp /opt/bonbon/assets/boot/* $T/
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth $T/bonbon.plymouth 200
update-alternatives --set default.plymouth $T/bonbon.plymouth
if [ -e /etc/default/grub ] && ! grep -q 'quiet splash' /etc/default/grub; then
  sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="quiet/GRUB_CMDLINE_LINUX_DEFAULT="quiet splash/' /etc/default/grub
fi
# Grafiktreiber schon beim Start laden, sonst laeuft die Animation in Notaufloesung
mkdir -p /etc/initramfs-tools/conf.d
echo FRAMEBUFFER=y > /etc/initramfs-tools/conf.d/bonbon-splash
update-initramfs -u
if [ -e /boot/grub/grub.cfg ]; then update-grub; fi
