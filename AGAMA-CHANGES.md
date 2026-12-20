# What build-iso.py changes on openSUSE's Agama ISO

The GeckoHarbor installer is openSUSE's Agama installer ISO with a few files added or replaced. No openSUSE
package, program or boot loader is changed. It is not an official openSUSE or Agama build (see the
[README](README.md#credits-and-licenses)). This page lists every change, where it is made in
[`build-iso.py`](build-iso.py), and why.

| On the ISO | Change | Code |
|---|---|---|
| `/geckoharbor.json` (new) | The installation profile Agama loads | [`PROFILE`](build-iso.py#L105), [`POST_SCRIPT`](build-iso.py#L71) |
| `/boot/grub2/grub.cfg` | Install entries renamed and given boot options | [`patch_grub()`](build-iso.py#L216), [`BOOT_OPTIONS`](build-iso.py#L114) |
| `/boot/x86_64/LiveOS/squashfs.img` | The live system: GeckoHarbor product, logo, host name | [`add_product()`](build-iso.py#L167), [`product_yaml()`](build-iso.py#L151) |
| Media check digest | A new SHA-256 digest; openSUSE's signature removed | [`main()`](build-iso.py#L291) |

## 1. The live system (what runs from the USB stick)

The live system is a squashfs image holding an ext4 file system (`LiveOS/rootfs.img`). `add_product()` unpacks it,
changes three things with `debugfs` (no root needed), checks the result with `e2fsck -fn`, and packs it again with
the same compression and block size. The build stops if the layout isn't what it expects.

### 1a. The product Agama offers

- **File:** `/usr/share/agama/products.d/geckoharbor.yaml` (new). Every other `*.yaml` in that folder is removed
  (openSUSE's Tumbleweed, Leap, MicroOS and other products).
- **What it is:** openSUSE's own `microos.yaml`, copied by [`product_yaml()`](build-iso.py#L151). Only what people
  see is changed; internal identifiers keep openSUSE's values:

  | Field | openSUSE | GeckoHarbor |
  |---|---|---|
  | `id` (internal) | `MicroOS` | `MicroOS`, unchanged |
  | `name` | openSUSE MicroOS | `GeckoHarbor` |
  | `description` | MicroOS's text | [`PRODUCT_DESCRIPTION`](build-iso.py#L122) |
  | `icon` | MicroOS's icon | `GeckoHarbor.svg` |
  | `translations` | translated descriptions | removed: they would describe MicroOS, not GeckoHarbor |

  The software, storage (btrfs, snapshots, read-only root) and boot settings, and `base_product: MicroOS` (what
  libzypp and the repositories use), stay exactly as openSUSE's MicroOS product has them. The build refuses to go on
  if any of these fields isn't found exactly once.
- **Why:** with one product, Agama selects it by itself and shows GeckoHarbor instead of a product list.

### 1b. The product's icon

- **File:** `/usr/share/agama/web_ui/assets/logos/GeckoHarbor.svg` (new), from [`LOGO_SVG`](build-iso.py#L125).
- **Why:** `geckoharbor.yaml` names it as its icon.

### 1c. The live system's host name

- **File:** `/etc/hostname` in the live system, replaced with `geckoharbor` ([`HOSTNAME`](build-iso.py#L121); the
  `cd /etc` / `rm hostname` / `write` commands in [`add_product()`](build-iso.py#L195)).
- **Before:** the live system called itself `agama`. Agama shows that under **System name**, and the installed NAS
  could keep it.
- **After:** Agama shows `geckoharbor`. A remote install can reach the installer at `geckoharbor.local`.
- **Checked:** the build reads `/etc/hostname` back and stops if it isn't `geckoharbor`.

## 2. The boot menu

- **File:** `/boot/grub2/grub.cfg`, the ISO's own boot menu ([`patch_grub()`](build-iso.py#L216)). Every line that
  isn't listed here is left as it was.
- **Changes:**
  - In each `menuentry` title, `openSUSE` becomes `GeckoHarbor` (for example **Install GeckoHarbor**).
  - Every `linux` line inside an entry whose title contains `Install` gets
    `inst.auto=label://<volume name>/geckoharbor.json inst.install=0 inst.finish=stop`:

    | Option | Effect |
    |---|---|
    | `inst.auto=label://<volume name>/geckoharbor.json` | Agama loads the profile from the ISO itself. The volume name is read from the ISO with `xorriso` ([`volume_id()`](build-iso.py#L143)), so it works from a USB stick or a virtual CD. |
    | `inst.install=0` | Agama applies the profile but doesn't start installing. Nothing is written until someone chooses the disk, sets the password and clicks **Install**. |
    | `inst.finish=stop` | After the install, Agama stops instead of rebooting, so the computer doesn't start the installer again from the stick. |

  - Entries that already have `inst.auto=` are left alone. The build stops if no install entry is found.
- **Not changed:** BIOS and UEFI booting, Secure Boot (the signed shim and GRUB stay openSUSE's), the kernel and the
  initrd.

## 3. The installation profile: `/geckoharbor.json`

A new file at the top of the ISO, written from [`PROFILE`](build-iso.py#L105):

- **`product.id`:** `MicroOS`, openSUSE's own product ID: the product from 1a, which shows as GeckoHarbor.
- **`software.extraRepositories`:** the GeckoHarbor repository, `https://geckoharbor.com/repo/`, with
  `gpgFingerprints: [FF769ED91D08224CBCB0B86260AFCBAD14A63025]`. Agama adds it itself and trusts only that key.
- **`software.packages`:**
  - `microos-nas` (GeckoHarbor);
  - `curl`;
  - `smartmontools` (disk health).

  They are installed by Agama like any other package, signature-checked.
- **`scripts.post`:** one script, run by Agama inside the new system (`chroot: true`) after the packages are
  installed. See section 4.

## 4. After the install: the post-install script

[`POST_SCRIPT`](build-iso.py#L71) runs once, inside the newly installed system. It makes no network calls.

1. **Keeps the GeckoHarbor repository** for later updates. Agama may not keep the repositories it added for the
   install, so the script writes `/etc/zypp/repos.d/geckoharbor.repo` unless a repository with that address already
   exists. The repository has GPG checks on for the repository, the packages and the metadata.
2. **Imports the GeckoHarbor signing key** into the new system's RPM database. The key is embedded in the script
   ([`SIGNING_KEY`](build-iso.py#L38)). If the install already imported it, this changes nothing.
3. **Checks** that `microos-nas` is installed (`rpm -q`). The script, and so the install, fails if it isn't.
4. **Turns the NAS service on:** `systemctl enable microos-nas.service`.
5. **Names the NAS** ([line 100](build-iso.py#L100)). If `/etc/hostname` is empty, or one of the installer's
   placeholder names, it becomes `geckoharbor`. The placeholders are:
   - `agama`
   - `localhost`
   - `localhost.localdomain`
   - `install`

   A name typed during the install is kept. It can be changed later in GeckoHarbor (**Admin → System name**), for
   example when there are several NAS on the network.
6. **Shows the address on the console:** `/etc/issue.d/90-geckoharbor.issue` adds "GeckoHarbor is installed. Open
   https://\4:5443 in a browser to set up this NAS." to the login screen. `\4` is replaced with the NAS's IPv4
   address by `agetty`.

## 5. The media check

openSUSE stamps a digest into its ISO and signs it, so **Check Medium & Install** can find a damaged stick. Changing
any file changes that digest, so ([`main()`](build-iso.py#L291)):

- **Before building:** `checkmedia` checks the Agama ISO against openSUSE's signed digest, and the build refuses a
  damaged or altered ISO. Otherwise the new digest would hide the damage. An optional `--sha256` also compares the
  download with openSUSE's published checksum.
- **After building:**
  - `tagmedia --clean` removes the old tag.
  - `tagmedia --digest sha256 --no-signature-tag` stamps a fresh digest, keeping the "check" flag if the original had
    it. openSUSE's signature is left out, because only openSUSE can sign.
  - `checkmedia` must pass on the new ISO.
- **The release** carries its own proof: `GeckoHarbor-x86_64.iso.sha256`, signed with the GeckoHarbor key
  (`.sha256.asc`).

## What stays openSUSE's

- Internal identifiers: the product ID (`MicroOS`), `base_product`, the ISO's volume name, the profile's keys, and
  Agama's D-Bus and API names. Only labels people see (product name, description, icon, boot menu titles) say
  GeckoHarbor.
- Every package in the live system and on the installed system, including Agama itself, the kernel, GRUB and
  shim.
- The partitioning, btrfs snapshots, read-only root and transactional updates of MicroOS.
- The installed system's openSUSE repositories. GeckoHarbor's repository is added beside them.

## Rebuilding

```
python3 build-iso.py agama-installer.x86_64-<version>.iso --sha256 agama-installer.x86_64-<version>.iso.sha256 --output GeckoHarbor-x86_64.iso
```

It needs `xorriso`, `squashfs`, `e2fsprogs` and `checkmedia`, and about 10 GB of free space. If a newer Agama ISO
changes any of the layouts above, the build stops with a message rather than producing a half-changed ISO.
