#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the GeckoHarbor x86-64 installer ISO from an openSUSE Agama installer ISO.

What changes on the Agama ISO (everything else, including BIOS, UEFI/Secure Boot and the USB-stick layout, stays):
  - /geckoharbor.json, an Agama profile: the MicroOS product; the GeckoHarbor repository added by Agama itself,
    trusted only with the GeckoHarbor signing key's fingerprint; microos-nas (and curl, smartmontools) installed by
    Agama like any package; a small post-install step without network access (keep the repository on the new system,
    turn the NAS service on, show the address to open on the login screen).
  - /boot/grub2/grub.cfg: the ISO's own boot menu, adjusted: the install entries are named GeckoHarbor and load the
    profile (inst.auto=label://<the ISO's volume name>/geckoharbor.json); inst.install=0 so nothing is installed
    until someone chooses the disk, sets the password and clicks Install; inst.finish=stop so it doesn't reboot
    into the installer again. Every other line is the original.
  - The media check: a fresh SHA-256 digest is stamped into the ISO (tagmedia), so "Check Medium & Install" works;
    openSUSE's signature of the original digest no longer fits and is removed (only openSUSE can sign that).

Usage: build-iso.py AGAMA.iso [--sha256 FILE-or-HASH] [--output GeckoHarbor-x86_64.iso]
Needs xorriso, and tagmedia/checkmedia (package checkmedia) for the media check.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

GECKOHARBOR_REPO = "https://geckoharbor.com/repo/"
SIGNING_FPR = "FF769ED91D08224CBCB0B86260AFCBAD14A63025"       # GeckoHarbor Signing Key <signing@geckoharbor.com>
SIGNING_KEY = """-----BEGIN PGP PUBLIC KEY BLOCK-----

mQINBGryFAgBEAC3BWNZyBScNc2I045q305uOBfIluzysiC2L7UlWySdNTphD6zf
k7EXHLKr4sdKyRpNDDV06bRn4S4ys+vXRN+l9bbpUTUK1i9h5e4OJsd7Io03OG1f
/DynzcLzOOvjj+zO/YEmPUAlp9zZYI1ZWf1V71IW/EyCQUuSPSwvVSFzLKoogqT6
OBG98cPgFSOOI5rRW0yqfGZLQa6jH0Pi/op0t5badEvQ9ehBedazkRRLjpp5AdSa
GNhE/N1eeUVUGOD1QrOkGbUY5ad8fVC5C/xaly4HzvMWPG4lFfGAb9Azn94JKO7+
MJKf3RPZuPfNZFoq/mazR7XNiPrmKHec7Ft6UoysvGCg/nZkS22o13mlob9q2FsC
nM6zYfgU832IgwsZ6IhXEA7bGiyY1BGmqoMb4Wel30Nk4WsX8UKnzJewN8dRTcEg
/s7X9E4HSVL7B5wTUbOKCWQzyMnfH9bNMlOq+kLoKFnBiCdxxpn3pBhnoPHXs3aQ
2pB0LahTbJvAv0NQc9aIBPt/yp6WsLT0M7D76MyaC0ddgsYEFbE4BmTeky9iq1QU
5iuoTdRsMTMFm5PFsUOH7amJPx/UC6Wxq3vdeWgaSdNAKIym0PeseAU3eLzdVheA
yVGU9/6tZg3WmbclIk1fSHTC552W7ioBcrGqYvmlw4WJg8ZBvejKGXvN5QARAQAB
tDFHZWNrb0hhcmJvciBTaWduaW5nIEtleSA8c2lnbmluZ0BnZWNrb2hhcmJvci5j
b20+iQJzBBMBCABdFiEE/3ae2R0IIky8sLhiYK/LrRSmMCUFAmryFAgbFIAAAAAA
BAAObWFudTIsMi41KzEuMTIsMiwyAhsDBQkFo5qABQsJCAcCAiICBhUKCQgLAgQW
AgMBAh4HAheAAAoJEGCvy60UpjAlcR4P/1XQjBQ1p3FHwAGQoVl7bpNUGTehSrdZ
zMmxBUnUiFbbP7DtpbB6WTwH3mj1fL31QKkLgChJzcbt0vNGnh/ZnWMC7OBr1Xiv
3i906fcJ5DnXCOrx/vx+18uQSzTFbDX2q7yGPVbn/ZngVln2iR1hHXAc89UzYdjp
kjtFzOjgU8zWlqJdHiFh3uBeLJwAbRnUpjXLVVduQlvvyqJ5Dgq57XEReJTjPA1b
sjxVVBe6gUTvBS4/WM7cqrTO8Gnuqc8ZtTPujRB1ZH5VOxsauWskqNgbCEZ9dcTz
HxDP+6Y1kgI+TwNZtAEWDpYQZAHksVfyUrkPPdxyftsCZ7OiNIU5nFaqrRBVxpdb
6czLi7yVQj0PWX1PhAsJn6SZYN9o/9kl5rDm8v69BhRYk5Qh/Y2RJuuI2IgGG2Ua
PTOoO0wr3pSOQxnSy2YVMqSKoXdYmGyJeBCXdWy36Qfaun6SpYLyHF1HFe83AyZ3
PvkD0D91Qd1Ds5CMdkFQuwVmSwD9mnJ30TpgRWSy68VIXDetv+21gD7vo/QZEACy
q4Fh+k6dgXK10WlRe7hWuWcfx1qhndW6cp2C9Ua7HpPssBchp63YQZyIz2UAaEBE
Q/oPsgOacWgHeyMoa4aGzev4PiWPlbJPctTFEkwawhtpwy+ZzTE5Cpx99CVfbkip
+sdnTErwW2jN
=ilTn
-----END PGP PUBLIC KEY BLOCK-----
"""

# after Agama installed the packages, inside the new system, without network access
POST_SCRIPT = f"""#!/usr/bin/bash
set -euo pipefail
# the GeckoHarbor repository, for updates later (Agama may not keep the repositories it added for the install)
repo=/etc/zypp/repos.d/geckoharbor.repo
if ! grep -qs '^baseurl={GECKOHARBOR_REPO}' /etc/zypp/repos.d/*.repo; then
    cat > "$repo" <<'REPO'
[geckoharbor]
name=GeckoHarbor
enabled=1
autorefresh=1
baseurl={GECKOHARBOR_REPO}
type=rpm-md
gpgcheck=1
repo_gpgcheck=1
pkg_gpgcheck=1
gpgkey={GECKOHARBOR_REPO}repodata/repomd.xml.key
REPO
fi
# the signing key in the new system's RPM database (no-op when the install imported it already)
key=$(mktemp)
trap 'rm -f "$key"' EXIT
cat > "$key" <<'KEY'
{SIGNING_KEY}KEY
rpm --import "$key"
rpm -q microos-nas >/dev/null
systemctl enable microos-nas.service
install -d /etc/issue.d
printf '%s\\n\\n' 'GeckoHarbor is installed. Open https://\\4:5443 in a browser to set up this NAS.' > /etc/issue.d/90-geckoharbor.issue
"""

PROFILE = {
    "product": {"id": "MicroOS"},
    "software": {
        "packages": ["microos-nas", "curl", "smartmontools"],
        "extraRepositories": [{"alias": "geckoharbor", "name": "GeckoHarbor", "url": GECKOHARBOR_REPO,
                               "gpgFingerprints": [SIGNING_FPR]}],
    },
    "scripts": {"post": [{"name": "geckoharbor", "chroot": True, "content": POST_SCRIPT}]},
}
BOOT_OPTIONS = "inst.install=0 inst.finish=stop"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(argv, **kw):
    return subprocess.run(argv, check=True, capture_output=True, text=True, **kw)


def volume_id(iso):
    out = run(["xorriso", "-indev", str(iso), "-pvd_info"]).stdout
    m = re.search(r"^Volume Id\s*:\s*(\S+)\s*$", out, re.M)
    if not m:
        raise SystemExit("Couldn't read the ISO's volume name")
    return m.group(1)


def patch_grub(text, label):
    """The ISO's own boot menu with the install entries named GeckoHarbor and loading the profile."""
    auto = f"inst.auto=label://{label}/geckoharbor.json {BOOT_OPTIONS}"
    out, in_install, patched = [], False, 0
    for line in text.splitlines():
        m = re.match(r'^(\s*menuentry\s+")([^"]*)(".*)$', line)
        if m:
            in_install = "Install" in m.group(2)
            line = m.group(1) + m.group(2).replace("openSUSE", "GeckoHarbor") + m.group(3)
        elif re.match(r"^\s*}\s*$", line):
            in_install = False
        elif in_install and re.match(r"^\s*linux\s", line) and "inst.auto=" not in line:
            line = line.rstrip() + " " + auto
            patched += 1
        out.append(line)
    if not patched:
        raise SystemExit("No install entry found in the ISO's boot menu: this Agama ISO has a different layout")
    return "\n".join(out) + "\n", patched


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("agama_iso", type=Path, help="the openSUSE Agama installer ISO (x86_64)")
    ap.add_argument("--sha256", help="its expected SHA-256: the hash, or the .sha256 file openSUSE publishes next to it")
    ap.add_argument("--output", type=Path, help="the GeckoHarbor ISO to write (default: GeckoHarbor-x86_64-<Agama snapshot>.iso)")
    a = ap.parse_args()
    base = a.agama_iso.resolve()
    if not base.is_file():
        ap.error("Give the Agama ISO as a local file")
    for tool in ("xorriso",):
        if not shutil.which(tool):
            ap.error(f"{tool} is needed")
    snap = re.search(r"Snapshot(\d{8})", base.name)
    output = (a.output or Path(f"GeckoHarbor-x86_64-{snap.group(1) if snap else 'Agama'}.iso")).resolve()
    if output.exists():
        ap.error(f"{output} exists already")

    digest = sha256(base)
    if a.sha256:
        want = Path(a.sha256).read_text().split()[0] if Path(a.sha256).is_file() else a.sha256.strip()
        if want.lower() != digest:
            ap.error(f"The Agama ISO's SHA-256 is {digest}, not {want}: download it again")
        print("Agama ISO: SHA-256 matches")
    else:
        print(f"Agama ISO: SHA-256 {digest} (not compared: pass --sha256 with openSUSE's .sha256 file to check it)")
    # the Agama ISO checks itself: openSUSE signed the digest stamped into it. A damaged or changed download fails
    # here; building on it would hide that behind the new ISO's fresh digest.
    if shutil.which("checkmedia"):
        print("Agama ISO: checking it against the digest openSUSE signed (a minute or two)…")
        res = subprocess.run(["checkmedia", str(base)], capture_output=True, text=True)
        result = (re.search(r"result:\s*(.+)", res.stdout) or [None, "?"])[1].strip()
        signed = re.search(r"signature:\s*ok", res.stdout) is not None
        if res.returncode != 0 or "wrong" in result:
            ap.error(f"The Agama ISO fails its own check ({result}): it is damaged or was changed. Download it again.")
        print(f"Agama ISO: {result}" + (", signed by openSUSE" if signed else ", NOT signed by openSUSE"))
    elif not a.sha256:
        print("checkmedia isn't installed and no --sha256 given: the Agama ISO isn't checked")
    label = volume_id(base)
    if not re.fullmatch(r"[A-Za-z0-9._-]+", label):
        ap.error(f"The volume name {label!r} can't be used in a label:// address")

    with tempfile.TemporaryDirectory(prefix="geckoharbor-iso-", dir=output.parent) as temp:
        work = Path(temp)
        run(["xorriso", "-osirrox", "on", "-indev", str(base), "-extract", "/boot/grub2/grub.cfg", str(work / "grub.orig")])
        grub, n = patch_grub((work / "grub.orig").read_text(), label)
        (work / "grub.cfg").write_text(grub)
        (work / "geckoharbor.json").write_text(json.dumps(PROFILE, indent=2) + "\n")
        print(f"Boot menu: {n} install entries load /geckoharbor.json from {label}")
        image = work / "out.iso"
        run(["xorriso", "-indev", str(base), "-outdev", str(image), "-boot_image", "any", "replay",
             "-map", str(work / "geckoharbor.json"), "/geckoharbor.json",
             "-map", str(work / "grub.cfg"), "/boot/grub2/grub.cfg", "-commit", "-end"])
        # the media check: a fresh digest; openSUSE's signature of the old one can't fit any more
        if shutil.which("tagmedia"):
            old = run(["tagmedia", "--show", str(base)]).stdout
            check = re.search(r"^check = 1", old, re.M) is not None
            run(["tagmedia", "--clean", str(image)])
            run(["tagmedia", "--digest", "sha256", "--no-signature-tag"] + (["--check"] if check else []) + [str(image)])
            if shutil.which("checkmedia"):
                res = subprocess.run(["checkmedia", str(image)], capture_output=True, text=True)
                if res.returncode != 0:
                    raise SystemExit("The new ISO failed its media check:\n" + res.stdout + res.stderr)
                print("Media check: passes")
        else:
            print("tagmedia isn't installed: 'Check Medium & Install' will report the medium as changed")
        output.hardlink_to(image)
    out_sum = sha256(output)
    output.with_name(output.name + ".sha256").write_text(f"{out_sum}  {output.name}\n")
    print(f"{out_sum}  {output.name}")


if __name__ == "__main__":
    main()
