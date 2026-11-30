# Certificates and provisioning profiles

`maclean certs` checks the code-signing setup that Xcode relies on and tells you, in one line per problem, what to do about it. It catches the problems that otherwise show up as a failed archive, such as `errSecInternalComponent`, an identity that looks valid but has no usable private key, or provisioning profiles left behind for a certificate that no longer exists.

```sh
maclean certs                  # grouped report with hints
maclean certs --json           # machine-readable, schema 1
maclean certs --test-signing   # also try signing with each identity (opt-in)
```

It is read-only. maclean never deletes, changes, imports or exports certificates or private keys. It never unlocks a keychain, never changes key access (`set-key-partition-list`) and never asks for a password. The only thing it can clean is provisioning profile files, through the `profiles-stale` target, and those go to the Trash.

## What it checks

### Signing identities

maclean reads `security find-identity -p codesigning`, which lists every certificate that has a private key and the reason macOS rejects the invalid ones. It reads the certificates themselves from the login and System keychains (`security find-certificate -a -Z -p`) and gets their name, team and dates from `/usr/bin/openssl x509`. Apple developer certificates without a private key are listed too.

| Status | Meaning | What to do |
|---|---|---|
| `ok` | Valid, with its private key | Nothing |
| `expiring` | Expires within 30 days (`CERT_WARN_DAYS`) | Renew it in Xcode → Settings → Accounts → Manage Certificates |
| `expired` | Past its end date (`CSSMERR_TP_CERT_EXPIRED`) | Create a new one in Xcode, then remove the old one in Keychain Access |
| `revoked` | Apple revoked it (`CSSMERR_TP_CERT_REVOKED`) | Create a new certificate in Xcode |
| `untrusted` | macOS doesn't trust the chain, usually because the Apple WWDR intermediate is missing | Install the intermediate from [apple.com/certificateauthority](https://www.apple.com/certificateauthority/) |
| `no-key` | An Apple Development, Distribution or Developer ID certificate whose private key is not on this Mac. Common for team certificates whose key lives on a teammate's Mac or a build server, so it is reported for information and never counts as a problem | Nothing if someone else signs with it. To sign on this Mac, import the `.p12` from the Mac that created it. If a newer certificate with the same name works, this is a leftover you can remove in Keychain Access |
| `duplicate` | An older certificate with the same name as a newer valid one. Xcode may pick either | Remove the older one in Keychain Access |
| `not-apple` | Self-signed (made with Certificate Assistant) or issued by another CA. Fine for local tools, but it can't sign apps for devices or the App Store | Nothing, unless you expected Xcode to use it |
| `key-unusable` | Only with `--test-signing`: signing failed with `errSecInternalComponent`, so the private key is damaged or inaccessible | Create a new certificate in Xcode, then download your profiles again |

### Apple intermediate certificates

maclean lists the "Apple Worldwide Developer Relations Certification Authority" certificates (G1 to G6) in the login and System keychains, and reports a problem when none is valid or when a certificate on your Mac was issued by a generation that isn't installed. Expired intermediates, such as the first generation that expired in 2023, are harmless. Apple root and intermediate certificates are never removed.

### Provisioning profiles

Profiles in `~/Library/MobileDevice/Provisioning Profiles` and `~/Library/Developer/Xcode/UserData/Provisioning Profiles` are decoded with `security cms -D -i` and read with Python's `plistlib`.

| Status | Meaning |
|---|---|
| `ok` | Valid, and at least one of its certificates has a private key on this Mac |
| `expiring` | Expires within `CERT_WARN_DAYS`. Xcode renews automatically managed profiles |
| `expired` | Past its expiration date |
| `orphaned` | None of its certificates has a private key on this Mac. Often a teammate's profile, or one an app or MDM installed. Reported for information: not a problem, and never moved to the Trash |
| `superseded` | A newer profile (by creation date) with the same name, team and app ID exists, and that newer profile itself works on this Mac (not expired, and one of its certificates has a private key here) |
| `unreadable` | macOS can't decode the file |

When the keychain can't be read, or lists no signing identities at all (a new Mac, CI, or a keychain outside the search list), maclean can't tell which profiles work, so none is called orphaned and none is stale. The same profile (same UUID) in both folders, or the same file reached through a symlinked folder, counts once. Dates are parsed the same way in every locale.

## Reading the Certificates screen

The Certificates tab in the app and `maclean certs` show the same values, in plain words. Here is what each one means.

### Columns

| Column | What it means |
|---|---|
| `Name` | The certificate's or profile's name, exactly as macOS stores it. An Apple certificate's name ends with your team ID in brackets, for example `Apple Development: Jane Appleseed (ABCDE12345)` |
| `Team` | Certificates only: the Apple developer team that owns the certificate. Certificates from the same team share it |
| `App` | Profiles only: the app the profile is for, the last part of its App ID (`com.example.notes` becomes `notes`) |
| `Expires` | The **last day the item works**. On that date it still works; the day after it does not. The What to do box and the details add how far away that is |
| `Status` | One plain badge, explained below. The app also shows a legend of the statuses on screen under the list |

### Dates

`Expires` is the end date. `Issued` (certificates) and `Created` (profiles) are when the item was made, not when it ends. Next to an end date maclean writes the distance in days, such as `in 326 days`, `today`, `in 1 day` or `35 days ago`. A `-` means the date could not be read. A certificate or profile with an unknown date is reported, never called expired.

### Team ID

Every Apple-issued certificate belongs to one Apple developer team, identified by a ten-character Team ID. Xcode uses it to match certificates, profiles and App IDs. Two certificates with the same name but different Team IDs are different certificates.

### SHA-1

The SHA-1 is a fingerprint that identifies one exact certificate. `maclean certs` prints its first eight characters, and the details show all of it. Two certificates with the same name still have different SHA-1 values, which is how maclean tells an old copy from a new one.

### Private key

A certificate is only half of a signing identity: the other half is its private key, which lives in your login keychain and never leaves the Mac. `Private key on this Mac` says whether the key is here. `No key here` means the certificate is installed but its key is not, often because a teammate or a build server made it, or because it came from an old Mac. Signing with it fails on this Mac; import the `.p12` from the Mac that made it if you need to sign here.

### Statuses

| Status | What it means |
|---|---|
| `OK` | Valid, and its private key is on this Mac |
| `Expiring` | Still works, but ends within `CERT_WARN_DAYS` days (30 by default) |
| `Expired` | Past its end date, so Xcode can't sign with it |
| `No key here` | The certificate is in your keychain but its private key isn't on this Mac. Signing with it fails here |
| `Older copy` | A newer certificate or profile with the same name replaces it |
| `Not from Apple` | Made with Keychain Access (self-signed) or issued by another CA; fine for local tools, but it can't sign apps |
| `Not trusted` | macOS doesn't trust the certificate chain, usually because the current Apple WWDR intermediate is missing |
| `Revoked` | Apple cancelled the certificate; create a new one |
| `Key blocked for codesign` | Only with `--test-signing`: the private key is damaged or inaccessible (`errSecInternalComponent`) |
| `Can't read` | macOS can't decode the profile file |

### Provisioning profile

A provisioning profile is a small signed file that tells Xcode which app, which devices and which certificates may be used together. It ends on its `Expires` date, and it stops working earlier if the certificate inside it is gone. `Certificates inside` in the details lists how many certificates it contains and how many of them have a private key on this Mac.

### Apple intermediate (WWDR)

The Apple Worldwide Developer Relations (WWDR) certificate is Apple's own certificate that vouches for yours. macOS needs a current one installed to trust an Apple-issued certificate. Old generations expiring is harmless, and maclean never removes a root or intermediate certificate.

## Testing that a key really works

An identity can look valid in `security find-identity` while its private key is unusable, for example after a login password reset damaged the keychain item. `maclean certs --test-signing` copies `/usr/bin/true` into a private temporary folder and signs that copy with each valid identity (`codesign --force --sign <SHA-1> --timestamp=none`). A failure with `errSecInternalComponent` marks the identity `key-unusable`.

This never runs unless you pass the flag, because macOS may show a keychain dialog asking to allow `codesign` to use the key. maclean doesn't answer it for you. The temporary copy is deleted afterwards.

## Cleaning stale profiles

```sh
maclean clean profiles-stale -n   # show what would happen
maclean clean profiles-stale      # move them to the Trash after one confirmation
```

`profiles-stale` moves your expired and superseded profiles to the Trash. "Yours" means the profile's team matches a signing certificate on this Mac, so profiles of other teams (for example ones an MDM or an app installed) are never moved. Orphaned, expiring and unreadable profiles are kept. `-n` and the confirmation list each profile by name and status. A profile with `--yes` (as schedules use) never runs careful targets such as this one, so name it explicitly. It is marked **!**, so `a` in the app, the `all-safe` profile and schedules never select it. Download a profile again in Xcode → Settings → Accounts → Download Manual Profiles, or let automatic signing fetch it.

In the interactive app, screen **3 Certificates** shows the same report with a "What to do" line for the focused row. Space selects individual stale profiles (certificates and working profiles can't be selected), and the selection also shows in Clean up › Profiles. After the review and a typed `y`, maclean collects the data again and moves each profile that is still stale, with the same checks as `profiles-stale` (a plain file directly inside one of the two profile folders, moved only to `~/.Trash`). `--test-signing` never runs from the app.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Nothing needs attention (statuses `ok`, `expiring`, `not-apple`, `no-key` and `orphaned` only) |
| `3` | At least one problem: any other status, or a missing WWDR intermediate while Apple-issued certificates are present |
| `1` or `2` | maclean itself failed, or the options were wrong |

## JSON

`maclean certs --json` prints one object. `schema` changes only when a field is removed or changes meaning. New fields may be added.

```json
{
  "schema": 1, "version": "1.2.2", "generated": 1795960082, "warn_days": 30,
  "keychain_readable": true, "test_signing": false, "problems": 2, "stale_profiles_kb": 32,
  "identities": [
    {"sha1": "1A2B…", "name": "Apple Development: Jane Appleseed (ABCDE12345)", "kind": "Apple Development",
     "team": "ABCDE12345", "issued": 1792504082, "expires": 1824040082, "has_private_key": true,
     "reason": "", "signing_test": "", "status": "ok", "hint": ""}
  ],
  "intermediates": {"ok": true, "missing": [], "hint": "",
    "certificates": [{"name": "Apple Worldwide Developer Relations Certification Authority",
                      "generation": "G3", "expires": 1898000000, "keychain": "System", "status": "ok"}]},
  "profiles": [
    {"path": "/Users/you/Library/…/0F1E….mobileprovision", "name": "Notes Ad Hoc", "uuid": "0F1E…",
     "app_id": "ABCDE12345.com.example.notes", "team": "ABCDE12345", "created": 1792000000,
     "expires": 1823000000, "kb": 16, "certificates": ["1A2B…"], "status": "superseded",
     "hint": "A newer profile with the same name exists. Remove this one."}
  ]
}
```

Dates are Unix seconds, `0` when unknown. `signing_test` is empty unless `--test-signing` ran, then `passed`, `failed` or `key-unusable`. `maclean scan --json` is unchanged apart from listing the `profiles-stale` target.

## For other front ends

`certs_collect` fills parallel arrays without printing anything, so the interactive UI can render the same data. The full contract is in the comment at the top of the `certificates` section of the script: `CERT_SHA1 CERT_NAME CERT_KIND CERT_TEAM CERT_ISSUED CERT_EXPIRES CERT_KEY CERT_REASON CERT_SIGNTEST CERT_STATUS CERT_HINT`, `WWDR_NAME WWDR_GEN WWDR_EXPIRES WWDR_KEYCHAIN WWDR_STATUS`, `PROF_PATH PROF_NAME PROF_UUID PROF_APPID PROF_TEAM PROF_CREATED PROF_EXPIRES PROF_CERTS PROF_KB PROF_STATUS PROF_HINT`, and the summary values `CERTS_PROBLEMS CERTS_STALE_KB CERTS_KEYCHAIN_OK CERTS_WWDR_OK CERTS_WWDR_MISSING CERTS_WWDR_HINT`.

`MACLEAN_DEMO=1` fills them with made-up data. `MACLEAN_SECURITY`, `MACLEAN_OPENSSL` and `MACLEAN_CODESIGN` point maclean at other binaries, which the tests in `tests/certs.zsh` use to run against fixtures.
