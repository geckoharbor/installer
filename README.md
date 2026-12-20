# GeckoHarbor installer

The installer ISO for [GeckoHarbor](https://geckoharbor.com), a free, open-source NAS built on openSUSE MicroOS.
It is openSUSE's own installer (Agama) with one addition: it installs MicroOS together with GeckoHarbor, so the NAS
is ready to set up in a browser when it starts.

**Download:** the newest ISO is under [Releases](https://github.com/geckoharbor/installer/releases/latest).

## Install

1. Download `GeckoHarbor-x86_64.iso` and its `.sha256` file, and check the download:
   ```
   sha256sum -c GeckoHarbor-x86_64.iso.sha256
   ```
   Optionally check that the checksum file is signed with the GeckoHarbor signing key
   (fingerprint `FF76 9ED9 1D08 224C BCB0 B862 60AF CBAD 14A6 3025`, also at
   [geckoharbor.com/download](https://geckoharbor.com/download/GeckoHarbor-signing-key.asc)):
   ```
   gpg --import GeckoHarbor-signing-key.asc
   gpg --verify GeckoHarbor-x86_64.iso.sha256.asc GeckoHarbor-x86_64.iso.sha256
   ```
2. Write it to a USB stick (everything on the stick is erased), for example with:
   - **Impression:** open Impression, select the USB stick, select the GeckoHarbor ISO, and click **Create**.
   - **[Fedora Media Writer](https://fedoraproject.org/workstation/download)** or **balenaEtcher**.
   - **The Linux command line** (replace `sdX` with the stick, not a disk):
     ```
     sudo dd if=GeckoHarbor-x86_64.iso of=/dev/sdX bs=4M status=progress oflag=sync
     ```

   It also works as a virtual CD in Proxmox, VirtualBox or virt-manager.
3. Start the computer from the stick and choose **Install GeckoHarbor**. Nothing is installed until you choose the
   disk, set the password and click **Install**: the disk you choose is erased.
4. When it is done, remove the stick and restart. Open `https://<the NAS's address>:5443` in a browser to set up the
   NAS. The address is shown on the NAS's screen.

## What is changed on openSUSE's installer

Nothing of openSUSE's software is changed. The ISO gets:
- in the installer, a **GeckoHarbor** product: openSUSE's MicroOS product (the same software, storage and boot
  settings) with GeckoHarbor's name, description and icon, as the only product;
- the live system named `geckoharbor` instead of `agama`, so Agama's System name is `geckoharbor`;
- `/geckoharbor.json`, an installation profile: the GeckoHarbor product, the GeckoHarbor repository
  (`https://geckoharbor.com/repo/`, trusted only with the signing key above) and the `microos-nas`, `curl` and
  `smartmontools` packages, plus a short post-install script. The script keeps the repository and the key, turns
  the NAS service on, names the NAS `geckoharbor` when it would otherwise be `agama`, `localhost` or nameless, and
  shows the address to open on the login screen;
- in the boot menu, the install entries are named GeckoHarbor and load that profile, without installing anything
  until you click Install, and without rebooting into the installer afterwards;
- a fresh media-check digest, so **Check Medium & Install** still works.

Every change, with the code that makes it: [AGAMA-CHANGES.md](AGAMA-CHANGES.md).

Each release says which openSUSE installer it was built from. `build-iso.py` builds it yourself from an Agama ISO:
```
python3 build-iso.py agama-installer.x86_64-<version>.iso --output GeckoHarbor-x86_64.iso
```
It needs `xorriso`, `squashfs`, `e2fsprogs` and `checkmedia` (no root), and refuses an Agama ISO that fails its own check (I had a corrupted ISO, and redownloaded a new ISO and it worked, two hours of troubleshooting).

## Help

Questions and problems: [r/GeckoHarbor](https://www.reddit.com/r/GeckoHarbor/) and the
[guide](https://geckoharbor.com/docs/). Security problems: please report them privately, see
[geckoharbor.com/security](https://geckoharbor.com/security/).

License: GPL-3.0-or-later (`build-iso.py`). openSUSE's installer is under its own licenses.
