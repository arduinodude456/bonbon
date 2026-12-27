# Bonbon 🍬
Schlanke Linux-Distribution (Ubuntu-Basis, ohne Snap) mit eigenem Desktop im Cinnamon-Stil. Farben sind standardmäßig invertiert.

![Desktop](screenshot.png)

## DChat
Öffentliche Lounge und private Chats, gleicher Server wie das AppDock-Plugin (Startmenü → Internet).

## Installieren
1. Unter **Releases** die `bonbon.iso` herunterladen.
2. Mit EtchDroid auf einen USB-Stick schreiben.
3. Im BIOS **Secure Boot ausschalten**, vom Stick starten.
4. „Bonbon installieren“ öffnen und den Ziel-Stick (mind. 8 GB) wählen. Er wird komplett gelöscht.

## Selbst bauen
GitHub Actions baut das Image (`.github/workflows/build.yml`).

- **Webify**: Website-Baukasten mit Ziehen und Ablegen, Vorlagen, Malwerkzeugen und HTML/CSS-Ansicht

- **Intranet**: eigenes WLAN mit eigenen Webseiten über einen ESP32 (USB)
- **KI im Intranet**: kleines Sprachmodell auf dem PC, Chat unter http://ki.bonbon/
