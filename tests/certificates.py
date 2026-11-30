"""Certificates screen: report-only certificates, and stale provisioning profiles
that move to the Trash only after the review and a typed y.

Runs the real UI (not demo mode) in a throwaway HOME. security, openssl and
codesign are fakes (MACLEAN_SECURITY / MACLEAN_OPENSSL / MACLEAN_CODESIGN), so no
keychain is read; any call other than the three read-only ones is recorded as
forbidden. Run: python3 -IB tests/certificates.py
"""
import datetime
import hashlib
import os
from pathlib import Path
import plistlib
import re
import shutil
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, TIMEOUT, current_tab

WWDR = "Apple Worldwide Developer Relations Certification Authority"
DAY = 86400

SECURITY = r'''#!/bin/sh
echo "$*" >> "$FIX/calls.log"
case $1 in
  find-identity) cat "$FIX/identities.txt" ;;
  find-certificate) case "$*" in *System.keychain) cat "$FIX/system.txt" ;; *) cat "$FIX/login.txt" ;; esac ;;
  cms) for f; do :; done; cat "$f" ;;
  *) echo "$*" >> "$FIX/forbidden.log"; exit 1 ;;
esac
'''
OPENSSL = r'''#!/bin/sh
[ "$1" = x509 ] || exit 1
while [ $# -gt 0 ]; do [ "$1" = -in ] && { shift; f=$1; }; shift; done
cat "$FIX/x509/$(sed -n 2p "$f")"
'''
RECORD = '#!/bin/sh\necho "$*" >> "$FIX/{name}.log"\nexit 1\n'


def sha(name):
    return hashlib.sha1(b"fixture-" + name.encode()).hexdigest().upper()


class CertificateScreenTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="maclean-certs-ui-")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.fix = self.home / "fix"
        tools = self.home / "bin"
        for directory in (self.fix / "x509", tools, self.home / ".Trash",
                          self.home / ".config" / "maclean"):
            directory.mkdir(parents=True)
        for name, body in (("security", SECURITY), ("openssl", OPENSSL),
                           ("codesign", RECORD.format(name="codesign")),
                           ("xcrun", RECORD.format(name="xcrun"))):
            (tools / name).write_text(body)
            (tools / name).chmod(0o755)
        (self.home / ".config" / "maclean" / "config.zsh").write_text("UI_ICONS=ascii\n")
        now = int(time.time())
        gmt = lambda t: time.strftime("%b %d %H:%M:%S %Y GMT", time.gmtime(t))
        certs = {
            "dev-ok": ("Apple Development: Jane Appleseed (ABCDE12345)", now - 30 * DAY, now + 300 * DAY),
            "dev-old": ("Apple Development: Old Laptop (ABCDE12345)", now - 400 * DAY, now - 20 * DAY),
        }
        (self.fix / "identities.txt").write_text(
            "Policy: Code Signing\n  Matching identities\n"
            f'  1) {sha("dev-ok")} "{certs["dev-ok"][0]}"\n'
            f'  2) {sha("dev-old")} "{certs["dev-old"][0]}" (CSSMERR_TP_CERT_EXPIRED)\n'
            "     2 identities found\n\n  Valid identities only\n"
            f'  1) {sha("dev-ok")} "{certs["dev-ok"][0]}"\n     1 valid identities found\n')
        login = ""
        for key, (cn, start, end) in certs.items():
            login += (f"SHA-1 hash: {sha(key)}\n-----BEGIN CERTIFICATE-----\n{key}\n"
                      "-----END CERTIFICATE-----\n")
            (self.fix / "x509" / key).write_text(
                f"subject= \n    commonName                = {cn}\n"
                "    organizationalUnitName    = ABCDE12345\n"
                f"issuer= \n    commonName                = {WWDR}\n"
                "    organizationalUnitName    = G3\n"
                f"notBefore={gmt(start)}\nnotAfter={gmt(end)}\n")
        (self.fix / "login.txt").write_text(login)
        (self.fix / "system.txt").write_text(
            f"SHA-1 hash: {sha('wwdr')}\n-----BEGIN CERTIFICATE-----\nwwdr\n-----END CERTIFICATE-----\n")
        (self.fix / "x509" / "wwdr").write_text(
            f"subject= \n    commonName                = {WWDR}\n    organizationalUnitName    = G3\n"
            "issuer= \n    commonName                = Apple Root CA\n"
            f"notBefore={gmt(now - 3000 * DAY)}\nnotAfter={gmt(now + 1000 * DAY)}\n")
        self.profiles = self.home / "Library" / "MobileDevice" / "Provisioning Profiles"
        self.profiles.mkdir(parents=True)
        dt = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(tzinfo=None)

        def profile(name, uid, created, expires):
            path = self.profiles / f"{uid}.mobileprovision"
            with open(path, "wb") as handle:
                plistlib.dump({"Name": name, "UUID": uid, "TeamIdentifier": ["ABCDE12345"],
                               "CreationDate": dt(created), "ExpirationDate": dt(expires),
                               "Entitlements": {"application-identifier": "ABCDE12345.com.example.notes"},
                               "DeveloperCertificates": [b"fixture-dev-ok"]}, handle)
            return path
        self.stale = profile("Old Notes", "11111111-AAAA-BBBB-CCCC-000000000001", now - 400 * DAY, now - 10 * DAY)
        self.live = profile("Live Notes", "22222222-AAAA-BBBB-CCCC-000000000002", now - 10 * DAY, now + 300 * DAY)
        self.env = dict(HOME=str(self.home), PATH=f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin",
                        LC_ALL="en_US.UTF-8", FIX=str(self.fix), MACLEAN_NO_ANIMATION="1",
                        MACLEAN_SECURITY=str(tools / "security"), MACLEAN_OPENSSL=str(tools / "openssl"),
                        MACLEAN_CODESIGN=str(tools / "codesign"))

    def ui(self, *args):
        terminal = Terminal(self, 110, list(args), no_color=True, home=self.home, env=self.env)
        terminal.settle(0.5)
        return terminal

    def add_certificate(self, key, name, start, end, reason=""):
        """Add one more signing identity and certificate to the fixtures."""
        suffix = f" ({reason})" if reason else ""
        path = self.fix / "identities.txt"
        text = path.read_text()
        text = text.replace("     2 identities found",
                            f'  3) {sha(key)} "{name}"{suffix}\n     2 identities found')
        if not reason:
            text = text.replace("     1 valid identities found",
                                f'  2) {sha(key)} "{name}"\n     1 valid identities found')
        path.write_text(text)
        login = self.fix / "login.txt"
        login.write_text(login.read_text() +
                         f"SHA-1 hash: {sha(key)}\n-----BEGIN CERTIFICATE-----\n{key}\n"
                         "-----END CERTIFICATE-----\n")
        gmt = lambda t: time.strftime("%b %d %H:%M:%S %Y GMT", time.gmtime(t))
        (self.fix / "x509" / key).write_text(
            f"subject= \n    commonName                = {name}\n"
            "    organizationalUnitName    = ABCDE12345\n"
            f"issuer= \n    commonName                = {WWDR}\n"
            "    organizationalUnitName    = G3\n"
            f"notBefore={gmt(start)}\nnotAfter={gmt(end)}\n")

    def wait_for(self, terminal, text):
        deadline = time.monotonic() + TIMEOUT
        while text.encode() not in terminal.output and time.monotonic() < deadline:
            terminal.read(0.1)
        self.assertIn(text.encode(), terminal.output, terminal.output[-800:])

    def assert_read_only(self):
        self.assertFalse((self.fix / "forbidden.log").exists(), "a keychain-changing call was made")
        self.assertFalse((self.fix / "codesign.log").exists(), "test signing ran without --test-signing")
        self.assertTrue(self.live.exists())

    def focus(self, terminal, label):
        screen = terminal.press(b"g")
        for _ in range(12):
            line = next((l for l in screen.splitlines() if label in l), "")
            if line.lstrip().startswith(">"):
                return screen
            screen = terminal.press(b"j")
        self.fail(f"Could not focus {label}:\n{screen}")

    def test_screen_reports_certificates_and_profiles(self):
        terminal = self.ui()
        screen = terminal.press(b"3")
        self.assertEqual(current_tab(screen), "Certificates")
        self.assertIn("1 needs attention", screen)
        self.assertIn("1 profile can go to Trash", screen)
        self.assertRegex(screen, r"Apple Development: Jane Appleseed.*ok OK")
        self.assertRegex(screen, r"Apple Development: Old Laptop.*x Expired")
        self.assertIn("Worldwide Developer Relations G3 is installed", screen)
        self.assertRegex(screen, r"\[ \] Old Notes.*x Expired")
        self.assertRegex(screen, r"\[-\] Live Notes.*ok OK")
        self.assertIn("What to do", screen)
        self.assertIn("Xcode -> Settings -> Accounts", screen)
        self.assertTrue(screen.isascii())
        # Certificates and working profiles are never selectable.
        screen = self.focus(terminal, "Old Laptop")
        screen = terminal.press(b" ")
        self.assertIn("never removes certificates", screen)
        self.focus(terminal, "Live Notes")
        screen = terminal.press(b" ")
        self.assertIn("still works", screen)
        self.assertNotRegex(screen.splitlines()[-2], r"\d+ selected")
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)
        self.assert_read_only()
        self.assertTrue(self.stale.exists())

    def test_stale_profile_moves_to_trash_only_after_review_and_y(self):
        terminal = self.ui()
        terminal.press(b"3")
        self.focus(terminal, "Old Notes")
        screen = terminal.press(b" ")
        self.assertRegex(screen.splitlines()[-2], r"1 selected")
        # The same selection shows in Clean up > Profiles.
        screen = terminal.press(b"2")
        for _ in range(5):
            screen = terminal.press(b"f")
        self.assertIn("[Profiles", screen)
        self.assertRegex(screen, r"\[x\] Old Notes")
        review = terminal.press(b"\r")
        self.assertIn("Review cleanup", review)
        self.assertIn("Moves to Trash", review)
        self.assertIn("Old Notes (profile)", review)
        self.assertTrue(self.stale.exists())
        screen = terminal.press(b"\x1b")
        self.assertTrue(self.stale.exists())
        terminal.press(b"x")
        terminal.send(b"y")
        self.wait_for(terminal, "Back to maclean")
        self.assertIn(b"Old Notes (profile)", terminal.output)
        self.assertIn(b"to Trash", terminal.output)
        self.assertIn(b"Moved 1 item", terminal.output)
        self.assertNotIn(b"Freed about 0 KB", terminal.output)
        self.assertFalse(self.stale.exists())
        trashed = list((self.home / ".Trash").glob("11111111-AAAA-BBBB-CCCC-000000000001 *.mobileprovision"))
        self.assertEqual(len(trashed), 1, list((self.home / ".Trash").iterdir()))
        history = (self.home / ".config" / "maclean" / "history.log").read_text()
        self.assertIn("provisioning-profile\tOld Notes", history)
        terminal.send(b"q\n")
        self.assertEqual(terminal.wait(), 0)
        self.assert_read_only()

    def test_profile_that_stops_being_stale_is_kept(self):
        terminal = self.ui()
        terminal.press(b"3")
        self.focus(terminal, "Old Notes")
        terminal.press(b" ")
        terminal.press(b"\r")
        # Before approval the file is renewed in place: it must not be moved.
        with open(self.stale, "rb") as handle:
            data = plistlib.load(handle)
        data["ExpirationDate"] = datetime.datetime.now() + datetime.timedelta(days=200)
        data["CreationDate"] = datetime.datetime.now()
        with open(self.stale, "wb") as handle:
            plistlib.dump(data, handle)
        terminal.send(b"y")
        self.wait_for(terminal, "Back to maclean")
        self.assertIn(b"1 skipped, no longer stale", terminal.output)
        self.assertNotIn(b"Moved 1 item", terminal.output)
        self.assertTrue(self.stale.exists())
        history = self.home / ".config" / "maclean" / "history.log"
        self.assertFalse(history.exists() and "failed" in history.read_text())
        terminal.send(b"q\n")
        self.assertEqual(terminal.wait(), 0)
        self.assert_read_only()

    def test_all_stale_row_names_its_profiles_in_review(self):
        terminal = self.ui()
        terminal.press(b"2")
        for _ in range(5):
            screen = terminal.press(b"f")
        self.assertIn("[Profiles", screen)
        screen = terminal.press(b"g")
        self.assertRegex(screen, r">.*Expired and replaced")
        review = terminal.press(b" \r")
        self.assertIn("Old Notes (expired", review)
        self.assertNotIn("Live Notes", review)
        terminal.send(b"\x1bq")
        self.assertEqual(terminal.wait(), 0)
        self.assertTrue(self.stale.exists())
        self.assert_read_only()

    def test_teammate_profiles_are_never_offered(self):
        # A profile whose certificate has no key here is reported, not trashable.
        with open(self.live, "rb") as handle:
            data = plistlib.load(handle)
        data["DeveloperCertificates"] = [b"fixture-teammate"]
        with open(self.live, "wb") as handle:
            plistlib.dump(data, handle)
        terminal = self.ui()
        screen = terminal.press(b"3")
        self.assertRegex(screen, r"\[-\] Live Notes.*No key here")
        self.focus(terminal, "Live Notes")
        screen = terminal.press(b" ")
        self.assertNotRegex(screen.splitlines()[-2], r"\d+ selected")
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)
        self.assertTrue(self.live.exists())
        self.assert_read_only()

    def test_dry_run_moves_nothing(self):
        terminal = self.ui("--dry-run")
        terminal.press(b"3")
        self.focus(terminal, "Old Notes")
        terminal.press(b" ")
        review = terminal.press(b"\r")
        self.assertIn("Review dry run", review)
        terminal.send(b"y")
        self.wait_for(terminal, "would move to Trash")
        self.wait_for(terminal, "Back to maclean")
        terminal.send(b"q\n")
        self.assertEqual(terminal.wait(), 0)
        self.assertTrue(self.stale.exists())
        self.assert_read_only()

    def test_screen_explains_columns_dates_and_details(self):
        now = int(time.time())
        self.add_certificate("dev-soon", "Apple Development: Soon Expiring (ABCDE12345)",
                             now - 100 * DAY, now + 20 * DAY)
        terminal = self.ui()
        screen = terminal.press(b"3")
        self.assertRegex(screen, r"Name\s+Team\s+Expires\s+Status")
        self.assertRegex(screen, r"Name\s+App\s+Expires\s+Status")
        # The What to do box starts with a plain sentence about the date.
        screen = self.focus(terminal, "Old Laptop")
        self.assertIn("Expired on", screen)
        self.assertRegex(screen, r"\([1-9]\d* days ago\)")
        screen = self.focus(terminal, "Soon Expiring")
        self.assertIn("Expires on", screen)
        self.assertRegex(screen, r"in \d+ days")
        screen = self.focus(terminal, "Jane Appleseed")
        self.assertIn("Valid until", screen)
        self.assertRegex(screen, r"in \d+ days")
        # i: every field in plain words, with the relative time next to the date.
        screen = terminal.press(b"i")
        self.assertIn("Private key on this Mac", screen)
        self.assertRegex(screen, r"Expires\s+\d+ \w{3} \d{4} \(in \d+ days\)")
        self.assertIn("Apple Development: signs apps you run on your own devices", screen)
        terminal.send(b"\x1bq")
        self.assertEqual(terminal.wait(), 0)
        self.assert_read_only()

    def test_legend_names_only_statuses_on_screen(self):
        terminal = self.ui()
        screen = terminal.press(b"3")
        self.assertIn("What the statuses mean", screen)
        self.assertRegex(screen, r"OK: valid")
        self.assertRegex(screen, r"Expired: past")
        self.assertRegex(screen, r"Profile: tells Xcode")
        self.assertNotIn("Expiring:", screen)
        self.assertNotIn("No key here:", screen)
        self.assertNotIn("Older copy:", screen)
        self.assertNotIn("Not from Apple:", screen)
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)
        self.assert_read_only()


class WhatToDoBoxTests(unittest.TestCase):
    """Demo mode: the What to do box under the list shows the whole hint."""
    FULL = "Create a new one in Xcode \u2192 Settings \u2192 Accounts \u2192 Manage Certificates; you can then remove this one in Keychain Access."

    def focus_expired(self, width, height=32):
        terminal = Terminal(self, width, [], no_color=True, height=height)
        terminal.settle()
        screen = terminal.press(b"3")
        for _ in range(14):
            focused = next((l for l in screen.splitlines() if re.match(r"\s*[>\u203a]", l)), "")
            if "Apple Development" in focused and "Expired" in focused:
                return terminal, screen
            screen = terminal.press(b"j")
        self.fail(f"Expired certificate not focused:\n{screen}")

    def box(self, screen):
        lines = screen.splitlines()
        start = next(i for i, l in enumerate(lines) if "What to do" in l)
        text = []
        for line in lines[start + 1:]:
            if not line.strip() or re.match(r"\s*[\u2500-]{10}", line) or re.search(r"enter Review|space Select|i Details", line):
                break
            text.append(line.strip())
        return " ".join(text)

    def focused_line(self, screen):
        return next((l for l in screen.splitlines() if re.match(r"\s*[>\u203a]", l)), "")

    def test_box_shows_the_whole_hint_at_width_90(self):
        terminal, screen = self.focus_expired(90)
        self.assertIn("Keychain Access.", self.box(screen))
        self.assertIn(self.FULL, re.sub(r"\s+", " ", self.box(screen)))
        self.assertIn("Apple Development", self.focused_line(screen))

    def test_box_is_whole_or_marked_at_narrow_widths(self):
        for width in (80, 60):
            with self.subTest(width=width):
                terminal, screen = self.focus_expired(width)
                self.assertIn("Apple Development", self.focused_line(screen))
                if "What to do" in screen:
                    box = re.sub(r"\s+", " ", self.box(screen))
                    self.assertTrue(box.endswith("Keychain Access.") or box.endswith("(i for details)"), box)
                    self.assertLessEqual(len(screen.splitlines()), 32)

    def test_long_hint_ends_with_pointer_to_details_when_it_cannot_fit(self):
        # The box needs 80 inner columns, so the outer window is 4 wider than before.
        terminal, screen = self.focus_expired(84)
        self.assertIn("What to do", screen)
        box = re.sub(r"\s+", " ", self.box(screen))
        self.assertTrue(box.endswith("Keychain Access.") or box.endswith("(i for details)"), box)
        self.assertNotRegex(box, r"in Keychain$")


if __name__ == "__main__":
    unittest.main(verbosity=2)
