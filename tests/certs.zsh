#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Fixture tests for maclean certs and the profiles-stale target. They run with
# a throwaway HOME and fake security, openssl and codesign binaries, so no
# keychain is read and nothing on your Mac is touched.   Usage: zsh tests/certs.zsh
emulate -R zsh
setopt pipe_fail extended_glob

ROOT=${0:A:h:h}
BIN=$ROOT/maclean
TMPD=$(mktemp -d -t maclean-certs-test) || exit 1
TMPD=${TMPD:A}
trap 'rm -rf -- "$TMPD"' EXIT
export HOME=$TMPD/home NO_COLOR=1 LC_ALL=en_US.UTF-8
unset XDG_CONFIG_HOME XDG_CACHE_HOME MACLEAN_DEMO
mkdir -p "$HOME/.Trash" "$TMPD/bin"

pass=0 fail=0
ok()   { print "  ✓ $1"; (( pass++ )); }
bad()  { print "  ✗ $1"; (( fail++ )); }
check() { local name=$1; shift; if "$@" >/dev/null 2>&1; then ok "$name"; else bad "$name"; fi; }

# ---- fake binaries -----------------------------------------------------------
cat > "$TMPD/bin/security" <<'EOF'
#!/bin/zsh
print -r -- "$*" >> "$FIX/calls.log"
case $1 in
  find-identity)
    [[ -e $FIX/identity-fail ]] && { print -u2 "security: SecKeychainSearchCopyNext failed"; exit 1; }
    cat "$FIX/identities.txt" ;;
  find-certificate)
    [[ ${@[-1]} == */System.keychain ]] && cat "$FIX/system.txt" || cat "$FIX/login.txt" ;;
  cms)
    f=${@[-1]}; grep -q CORRUPT "$f" && { print -u2 "security: failed to decode"; exit 1; }
    cat "$f" ;;
  *) print -r -- "$*" >> "$FIX/forbidden.log"; exit 1 ;;
esac
EOF
cat > "$TMPD/bin/openssl" <<'EOF'
#!/bin/zsh
print -r -- "$*" >> "$FIX/openssl.log"
[[ $1 == x509 ]] || exit 1
while (( $# )); do [[ $1 == -in ]] && { shift; f=$1; }; shift; done
id=$(sed -n 2p "$f")
cat "$FIX/x509/$id"
EOF
cat > "$TMPD/bin/codesign" <<'EOF'
#!/bin/zsh
print -r -- "$*" >> "$FIX/codesign.log"
while (( $# )); do [[ $1 == --sign ]] && { shift; sha=$1; }; shift; done
grep -qx "$sha" "$FIX/badkeys" 2>/dev/null && { print -u2 "probe: errSecInternalComponent"; exit 1; }
exit 0
EOF
chmod +x "$TMPD/bin/"*
export MACLEAN_SECURITY=$TMPD/bin/security MACLEAN_OPENSSL=$TMPD/bin/openssl MACLEAN_CODESIGN=$TMPD/bin/codesign

# ---- fixtures ------------------------------------------------------------------
# make_fixture DIR full|healthy writes keychain output and provisioning profiles.
# Certificate "DER" bytes are b"fixture-<id>", so their SHA-1 is known to both sides.
make_fixture() {
  /usr/bin/python3 -I - "$1" "$2" "$HOME" <<'EOF'
import sys, os, time, hashlib, plistlib, datetime, uuid
fix, mode, home = sys.argv[1:4]
now = int(time.time()); day = 86400
os.makedirs(fix + "/x509", exist_ok=True)
def sha(i): return hashlib.sha1(b"fixture-" + i.encode()).hexdigest().upper()
def gmt(t): return time.strftime("%b %d %H:%M:%S %Y GMT", time.gmtime(t))
WW = "Apple Worldwide Developer Relations Certification Authority"
# id: (CN, subject OU, issuer CN, issuer OU, notBefore, notAfter, identity?, reason, keychain)
certs = {
 "dev-ok":      ("Apple Development: Jane Appleseed (ABCDE12345)", "ABCDE12345", WW, "G3", now-30*day, now+335*day, True, "", "login"),
 "dev-dup":     ("Apple Development: Jane Appleseed (ABCDE12345)", "ABCDE12345", WW, "G3", now-300*day, now+65*day, True, "", "login"),
 "dev-expired": ("Apple Development: Old Laptop (ABCDE12345)", "ABCDE12345", WW, "G3", now-400*day, now-35*day, True, "CSSMERR_TP_CERT_EXPIRED", "login"),
 "dist-revoked":("Apple Distribution: Example Co (ABCDE12345)", "ABCDE12345", WW, "G3", now-100*day, now+265*day, True, "CSSMERR_TP_CERT_REVOKED", "login"),
 "dist-untrust":("iPhone Distribution: Example Co (FGHIJ67890)", "FGHIJ67890", WW, "G4", now-100*day, now+265*day, True, "CSSMERR_TP_NOT_TRUSTED", "login"),
 "dist-nokey":  ("Apple Distribution: Jane Appleseed (ABCDE12345)", "ABCDE12345", WW, "G3", now-50*day, now+315*day, False, "", "login"),
 "devid-soon":  ("Developer ID Application: Example Co (ABCDE12345)", "ABCDE12345", "Developer ID Certification Authority", "G2", now-1800*day, now+10*day, True, "", "login"),
 "self":        ("Local Signing CA", "", "Local Signing CA", "", now-20*day, now+345*day, True, "CSSMERR_TP_NOT_TRUSTED", "login"),
 "badkey":      ("Apple Development: Corrupt Key (ABCDE12345)", "ABCDE12345", WW, "G3", now-10*day, now+355*day, True, "", "login"),
 "vpn":         ("vpn.example.com", "", "Example Corp CA", "", now-10*day, now+355*day, False, "", "login"),
 "wwdr-g3":     (WW, "G3", "Apple Root CA", "Apple Certification Authority", now-3000*day, now+1180*day, False, "", "System"),
 "wwdr-g1":     (WW, "Apple Worldwide Developer Relations", "Apple Root CA", "Apple Certification Authority", now-5000*day, now-1010*day, False, "", "login"),
}
if mode == "healthy":
    certs = {k: certs[k] for k in ("dev-ok", "wwdr-g3")}
ids = [(k, v) for k, v in certs.items() if v[6]]
with open(fix + "/identities.txt", "w") as f:
    f.write("Policy: Code Signing\n  Matching identities\n")
    for n, (k, v) in enumerate(ids, 1):
        f.write('  %d) %s "%s"%s\n' % (n, sha(k), v[0], " (%s)" % v[7] if v[7] else ""))
    f.write("     %d identities found\n\n  Valid identities only\n" % len(ids))
    valid = [(k, v) for k, v in ids if not v[7]]
    for n, (k, v) in enumerate(valid, 1):
        f.write('  %d) %s "%s"\n' % (n, sha(k), v[0]))
    f.write("     %d valid identities found\n" % len(valid))
for kc in ("login", "System"):
    with open(fix + "/%s.txt" % kc.lower(), "w") as f:
        for k, v in certs.items():
            if v[8] != kc: continue
            f.write("SHA-256 hash: %s\nSHA-1 hash: %s\n-----BEGIN CERTIFICATE-----\n%s\n-----END CERTIFICATE-----\n" % ("0" * 64, sha(k), k))
for k, v in certs.items():
    with open(fix + "/x509/" + k, "w") as f:
        f.write("subject= \n    commonName                = %s\n" % v[0])
        if v[1]: f.write("    organizationalUnitName    = %s\n" % v[1])
        f.write("    countryName               = US\nissuer= \n    commonName                = %s\n" % v[2])
        if v[3]: f.write("    organizationalUnitName    = %s\n" % v[3])
        f.write("notBefore=%s\nnotAfter=%s\n" % (gmt(v[4]), gmt(v[5])))
with open(fix + "/badkeys", "w") as f:
    f.write(sha("badkey") + "\n")
md = home + "/Library/MobileDevice/Provisioning Profiles"
ud = home + "/Library/Developer/Xcode/UserData/Provisioning Profiles"
os.makedirs(md, exist_ok=True); os.makedirs(ud, exist_ok=True)
for d in (md, ud):
    for f in os.listdir(d): os.remove(os.path.join(d, f))
def dt(t): return datetime.datetime.utcfromtimestamp(t)
def prof(d, fname, name, created, expires, cert_ids, uid=None, team="ABCDE12345", app="com.example.notes"):
    uid = uid or str(uuid.uuid4()).upper()
    p = {"Name": name, "UUID": uid, "TeamIdentifier": [team], "CreationDate": dt(created), "ExpirationDate": dt(expires),
         "Entitlements": {"application-identifier": team + "." + app},
         "DeveloperCertificates": [b"fixture-" + c.encode() for c in cert_ids]}
    with open(os.path.join(d, fname), "wb") as f: plistlib.dump(p, f)
    return uid
same = prof(md, "p-ok.mobileprovision", "Notes Dev", now-10*day, now+300*day, ["dev-ok"])
if mode == "healthy":
    sys.exit(0)
prof(md, "p-superseded.mobileprovision", "Notes Dev", now-100*day, now+200*day, ["dev-ok"])
prof(md, "p-expired.mobileprovision", "Notes Old", now-400*day, now-5*day, ["dev-ok"])
prof(md, "p-orphaned.mobileprovision", "Notes Store", now-20*day, now+340*day, ["dist-nokey"])
prof(md, "p-expiring.mobileprovision", "Notes Beta", now-350*day, now+10*day, ["dev-dup", "dev-ok"])
with open(os.path.join(md, "p-unreadable.mobileprovision"), "w") as f: f.write("CORRUPT\n")
prof(ud, "p-mac.provisionprofile", "Notes Mac", now-5*day, now+360*day, ["dev-ok"])
prof(ud, same + ".mobileprovision", "Notes Dev", now-10*day, now+300*day, ["dev-ok"], uid=same)
# A newer same-name profile for another app, and one for a teammate's certificate
# (no key here), must not make the working Notes Dev profile "superseded".
prof(md, "p-otherapp.mobileprovision", "Notes Dev", now-5*day, now+300*day, ["dev-ok"], app="com.example.widget")
prof(md, "p-teammate.mobileprovision", "Notes Dev", now-2*day, now+300*day, ["dist-nokey"])
# An expired profile an app or MDM installed for another team is not yours to trash.
prof(md, "p-mdm.mobileprovision", "Intune MDM Agent DevID Dist", now-400*day, now-3*day, ["vpn"], team="UBF8T346G9", app="com.microsoft.intune")
EOF
}

FULL=$TMPD/full HEALTHY=$TMPD/healthy
make_fixture "$HEALTHY" healthy || { print "fixture generation failed"; exit 1; }
make_fixture "$FULL" full || { print "fixture generation failed"; exit 1; }
export FIX=$FULL
MD="$HOME/Library/MobileDevice/Provisioning Profiles"
UD="$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles"

# q JSONFILE EXPR: evaluate a test-authored Python expression over the parsed JSON d (no outside input).
q() { /usr/bin/python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); r=eval(sys.argv[2]); sys.exit(0 if r else 1)' "$1" "$2"; }
st() { print -r -- "[x['status'] for x in d['$1'] if x['$2']==$3]"; }

print "maclean certs tests"
check "syntax"                         zsh -n "$BIN"

"$BIN" certs --json > "$TMPD/full.json"; code=$?
check "certs --json is valid JSON"     /usr/bin/python3 -I -m json.tool "$TMPD/full.json"
check "exit code 3 with problems"      test $code -eq 3
check "schema is 1"                    q "$TMPD/full.json" 'd["schema"] == 1 and isinstance(d["problems"], int) and d["problems"] > 0'
check "keychain readable"              q "$TMPD/full.json" 'd["keychain_readable"] is True'
check "nine signing certificates"      q "$TMPD/full.json" 'len(d["identities"]) == 9'
check "unrelated certificate skipped"  q "$TMPD/full.json" 'all(x["name"] != "vpn.example.com" for x in d["identities"])'
check "cert ok"                        q "$TMPD/full.json" "$(st identities name "'Apple Development: Jane Appleseed (ABCDE12345)'") == ['ok','duplicate'] or $(st identities name "'Apple Development: Jane Appleseed (ABCDE12345)'") == ['duplicate','ok']"
check "cert duplicate is the older"    q "$TMPD/full.json" '[x["expires"] for x in d["identities"] if x["status"]=="duplicate"][0] < [x["expires"] for x in d["identities"] if x["status"]=="ok" and "Jane" in x["name"]][0]'
check "cert expired"                   q "$TMPD/full.json" "$(st identities name "'Apple Development: Old Laptop (ABCDE12345)'") == ['expired']"
check "cert revoked"                   q "$TMPD/full.json" "$(st identities name "'Apple Distribution: Example Co (ABCDE12345)'") == ['revoked']"
check "cert untrusted"                 q "$TMPD/full.json" "$(st identities name "'iPhone Distribution: Example Co (FGHIJ67890)'") == ['untrusted']"
check "untrusted hint names WWDR G4"   q "$TMPD/full.json" '"G4" in [x["hint"] for x in d["identities"] if x["status"]=="untrusted"][0]'
check "cert no-key"                    q "$TMPD/full.json" "$(st identities name "'Apple Distribution: Jane Appleseed (ABCDE12345)'") == ['no-key']"
check "no-key has no private key"      q "$TMPD/full.json" '[x["has_private_key"] for x in d["identities"] if x["status"]=="no-key"] == [False]'
check "cert expiring"                  q "$TMPD/full.json" "$(st identities name "'Developer ID Application: Example Co (ABCDE12345)'") == ['expiring']"
check "self-signed is not-apple"       q "$TMPD/full.json" "$(st identities name "'Local Signing CA'") == ['not-apple']"
check "kind and team parsed"           q "$TMPD/full.json" 'any(x["kind"]=="Apple Development" and x["team"]=="ABCDE12345" for x in d["identities"])'
check "bad key looks ok without test"  q "$TMPD/full.json" "$(st identities name "'Apple Development: Corrupt Key (ABCDE12345)'") == ['ok']"
check "every problem has a hint"       q "$TMPD/full.json" 'all(x["hint"] for x in d["identities"] + d["profiles"] if x["status"] != "ok")'
check "WWDR valid one found"           q "$TMPD/full.json" 'd["intermediates"]["ok"] is True'
check "WWDR generations"               q "$TMPD/full.json" 'sorted((c["generation"], c["status"], c["keychain"]) for c in d["intermediates"]["certificates"]) == [("G1","expired","login"),("G3","ok","System")]'
check "WWDR G4 reported missing"       q "$TMPD/full.json" 'd["intermediates"]["missing"] == ["G4"] and "apple.com/certificateauthority" in d["intermediates"]["hint"]'
check "eleven profiles"                q "$TMPD/full.json" 'len(d["profiles"]) == 11'
check "profile ok"                     q "$TMPD/full.json" "$(st profiles path "'$MD/p-ok.mobileprovision'") == ['ok']"
check "same UUID copy not superseded"  q "$TMPD/full.json" "[x['status'] for x in d['profiles'] if x['path'].startswith('$UD/') and x['name']=='Notes Dev'] == ['ok']"
check "profile superseded"             q "$TMPD/full.json" "$(st profiles path "'$MD/p-superseded.mobileprovision'") == ['superseded']"
check "profile expired"                q "$TMPD/full.json" "$(st profiles path "'$MD/p-expired.mobileprovision'") == ['expired']"
check "profile orphaned"               q "$TMPD/full.json" "$(st profiles path "'$MD/p-orphaned.mobileprovision'") == ['orphaned']"
check "profile expiring"               q "$TMPD/full.json" "$(st profiles path "'$MD/p-expiring.mobileprovision'") == ['expiring']"
check "profile unreadable"             q "$TMPD/full.json" "$(st profiles path "'$MD/p-unreadable.mobileprovision'") == ['unreadable']"
check ".provisionprofile is read"      q "$TMPD/full.json" "$(st profiles path "'$UD/p-mac.provisionprofile'") == ['ok']"
check "profile fields"                 q "$TMPD/full.json" 'all(p["app_id"]=="ABCDE12345.com.example.notes" and p["team"]=="ABCDE12345" and p["kb"]>0 and len(p["uuid"])==36 for p in d["profiles"] if p["status"]!="unreadable" and not p["path"].endswith(("otherapp.mobileprovision","mdm.mobileprovision")))'
check "other app id never supersedes"  q "$TMPD/full.json" "$(st profiles path "'$MD/p-otherapp.mobileprovision'") == ['ok']"
check "teammate profile is orphaned"   q "$TMPD/full.json" "$(st profiles path "'$MD/p-teammate.mobileprovision'") == ['orphaned']"
check "unusable newer copy no supersede" q "$TMPD/full.json" "$(st profiles path "'$MD/p-ok.mobileprovision'") == ['ok']"
check "orphaned hint is not 'remove'"  q "$TMPD/full.json" 'all("Trash" not in p["hint"] and "remove it" not in p["hint"] for p in d["profiles"] if p["status"]=="orphaned")'
check "foreign expired profile"        q "$TMPD/full.json" "$(st profiles path "'$MD/p-mdm.mobileprovision'") == ['expired']"
check "no-key and orphaned not problems" q "$TMPD/full.json" 'd["problems"] == len([x for x in d["identities"] + d["profiles"] if x["status"] not in ("ok","expiring","not-apple","no-key","orphaned")]) + (1 if d["intermediates"]["hint"] else 0)'
check "profile certificate SHA-1s"     q "$TMPD/full.json" "[p['certificates'] for p in d['profiles'] if p['path']=='$MD/p-ok.mobileprovision'][0] == ['$(print -n fixture-dev-ok | shasum -a 1 | awk '{print toupper($1)}')']"
check "stale is expired+replaced, own" q "$TMPD/full.json" 'd["stale_profiles_kb"] == sum(p["kb"] for p in d["profiles"] if p["status"] in ("expired","superseded") and p["team"]=="ABCDE12345")'
check "--test-signing not used"        test ! -e "$FIX/codesign.log"
check "no forbidden security calls"    test ! -e "$FIX/forbidden.log"

"$BIN" certs > "$TMPD/full.txt"; code=$?
check "human report exit 3"            test $code -eq 3
check "report has identities"          grep -q 'SIGNING IDENTITIES' "$TMPD/full.txt"
check "report has intermediates"       grep -q 'APPLE INTERMEDIATE CERTIFICATES' "$TMPD/full.txt"
check "report has profiles"            grep -q 'PROVISIONING PROFILES' "$TMPD/full.txt"
check "report hint for no-key"         grep -q 'Manage Certificates' "$TMPD/full.txt"
check "report suggests profiles-stale" grep -q 'maclean clean profiles-stale' "$TMPD/full.txt"
check "report has no escape codes"     zsh -c "! grep -q $'\e' '$TMPD/full.txt'"
check "report has column headings"     zsh -c "grep -q 'Name .*Expires .*SHA-1 (start)' '$TMPD/full.txt' && grep -q 'Name .*Expires .*Size' '$TMPD/full.txt'"
check "report dates say what they are" zsh -c "grep -qE 'expires [0-9]{4}-[0-9]{2}-[0-9]{2} \(in [0-9]+ days\)' '$TMPD/full.txt' && grep -qE 'expired [0-9]{4}-[0-9]{2}-[0-9]{2} \([0-9]+ days ago\)' '$TMPD/full.txt'"
check "report uses plain status labels" zsh -c "grep -q 'no private key on this Mac' '$TMPD/full.txt' && grep -q 'older copy' '$TMPD/full.txt' && grep -q 'not from Apple' '$TMPD/full.txt' && ! grep -qE '(no-key|orphaned|superseded)\$' '$TMPD/full.txt'"
check "report has a status legend"     zsh -c "grep -q 'What the statuses mean' '$TMPD/full.txt' && grep -q 'OK: valid' '$TMPD/full.txt' && grep -q 'Profile: tells Xcode' '$TMPD/full.txt' && grep -q 'Apple intermediate (WWDR)' '$TMPD/full.txt'"
check "legend skips absent statuses"   zsh -c "! grep -q 'Key blocked for codesign:' '$TMPD/full.txt'"
check "JSON keys unchanged"            q "$TMPD/full.json" 'set(d) == {"schema","version","generated","warn_days","keychain_readable","test_signing","problems","stale_profiles_kb","identities","intermediates","profiles"} and set(d["intermediates"]) == {"ok","missing","hint","certificates"} and all(set(x) == {"name","generation","expires","keychain","status"} for x in d["intermediates"]["certificates"]) and all(set(x) == {"sha1","name","kind","team","issued","expires","has_private_key","reason","signing_test","status","hint"} for x in d["identities"]) and all(set(x) == {"path","name","uuid","app_id","team","created","expires","kb","certificates","status","hint"} for x in d["profiles"])'
check "extra argument fails"           zsh -c "! '$BIN' certs bogus"
check "--test-signing elsewhere fails" zsh -c "'$BIN' scan --test-signing; (( \$? == 2 ))"
check "still no codesign call"         test ! -e "$FIX/codesign.log"

# ---- opt-in test signing
"$BIN" certs --json --test-signing > "$TMPD/sign.json"
check "test signing runs codesign"     test -s "$FIX/codesign.log"
check "bad key is key-unusable"        q "$TMPD/sign.json" "$(st identities name "'Apple Development: Corrupt Key (ABCDE12345)'") == ['key-unusable']"
check "good key passed"                q "$TMPD/sign.json" '[x["signing_test"] for x in d["identities"] if x["status"]=="ok"] == ["passed"]'
check "only usable identities signed"  zsh -c "! grep -qE '$(print -n fixture-dev-expired | shasum -a 1 | awk '{print toupper($1)}')|$(print -n fixture-dist-nokey | shasum -a 1 | awk '{print toupper($1)}')' '$FIX/codesign.log'"
check "signs a temp copy, not /usr/bin" zsh -c "! grep -q ' /usr/bin/true' '$FIX/codesign.log'"
check "test_signing flag in JSON"      q "$TMPD/sign.json" 'd["test_signing"] is True'

# ---- warning days are configurable
mkdir -p "$HOME/.config/maclean"
print 'CERT_WARN_DAYS=5' > "$HOME/.config/maclean/config.zsh"
"$BIN" certs --json > "$TMPD/warn.json"
check "CERT_WARN_DAYS=5 hides 10-day warning" q "$TMPD/warn.json" "$(st profiles path "'$MD/p-expiring.mobileprovision'") == ['ok']"
rm -f "$HOME/.config/maclean/config.zsh"

# ---- unreadable keychain: never call profiles orphaned
: > "$FIX/identity-fail"
"$BIN" certs --json > "$TMPD/nokc.json"
check "unreadable keychain reported"   q "$TMPD/nokc.json" 'd["keychain_readable"] is False'
check "no orphaned without keychain"   q "$TMPD/nokc.json" 'all(p["status"] != "orphaned" for p in d["profiles"])'
rm -f "$FIX/identity-fail"

# ---- no identities at all (new Mac, CI, keychain outside the search list)
cp "$FIX/identities.txt" "$TMPD/identities.saved"
printf 'Policy: Code Signing\n  Matching identities\n     0 identities found\n\n  Valid identities only\n     0 valid identities found\n' > "$FIX/identities.txt"
"$BIN" certs --json > "$TMPD/noid.json"
check "zero identities: can't tell"    q "$TMPD/noid.json" 'd["keychain_readable"] is False and all(p["status"] != "orphaned" for p in d["profiles"])'
check "zero identities: nothing stale" q "$TMPD/noid.json" 'd["stale_profiles_kb"] == 0'
"$BIN" clean profiles-stale -y >/dev/null 2>&1
check "zero identities: -y moves none" test -f "$MD/p-ok.mobileprovision" -a -f "$MD/p-expired.mobileprovision" -a -f "$MD/p-superseded.mobileprovision"
cp "$TMPD/identities.saved" "$FIX/identities.txt"

# ---- dates parse in any locale (openssl prints English month names)
LC_ALL=de_DE.UTF-8 LANG=de_DE.UTF-8 "$BIN" certs --json > "$TMPD/de.json"
check "German locale: dates parsed"    q "$TMPD/de.json" 'all(x["expires"] > 0 for x in d["identities"])'
check "German locale: same statuses"   q "$TMPD/de.json" 'sorted(x["status"] for x in d["identities"]) == sorted(x["status"] for x in json.load(open(sys.argv[1].replace("de.json","full.json")))["identities"])'
check "German locale: WWDR G1 expired" q "$TMPD/de.json" 'sorted(c["status"] for c in d["intermediates"]["certificates"]) == ["expired","ok"]'

# ---- a symlinked profile folder lists each file once
mv "$UD" "$UD.real" && ln -s "$MD" "$UD"
"$BIN" certs --json > "$TMPD/link.json"
check "symlinked folder deduplicated"  q "$TMPD/link.json" 'len(d["profiles"]) == len(set(p["uuid"] or p["path"] for p in d["profiles"])) == 9'
rm "$UD" && mv "$UD.real" "$UD"

# ---- healthy Mac
FIX=$HEALTHY make_fixture "$HEALTHY" healthy
FIX=$HEALTHY "$BIN" certs --json > "$TMPD/healthy.json"; code=$?
check "healthy exit code 0"            test $code -eq 0
check "healthy has no problems"        q "$TMPD/healthy.json" 'd["problems"] == 0 and d["stale_profiles_kb"] == 0'
check "healthy report says so"         zsh -c "FIX='$HEALTHY' '$BIN' certs | grep -q 'looks healthy'"
make_fixture "$FULL" full

# ---- profiles-stale target
check "target is listed"               zsh -c "'$BIN' list | grep -q 'profiles-stale !'"
"$BIN" scan --json -f > "$TMPD/scan.json"
check "scan JSON keeps its shape"      q "$TMPD/scan.json" 'set(d) == {"version","free_kb","targets"} and all(set(t) == {"id","group","label","kb","careful","note"} for t in d["targets"])'
check "target is careful in scan"      q "$TMPD/scan.json" '[t["careful"] for t in d["targets"] if t["id"]=="profiles-stale"] == [True]'
check "target group"                   q "$TMPD/scan.json" '[t["group"] for t in d["targets"] if t["id"]=="profiles-stale"] == ["Certificates & profiles"]'
check "all-safe profile skips it"      zsh -c "! '$BIN' clean -p all-safe -n | grep -q profiles-stale"
check "light profile skips it"         zsh -c "! '$BIN' clean -p light -n | grep -q profiles-stale"
"$BIN" clean profiles-stale -n > "$TMPD/dry.txt" 2>&1
check "dry run keeps profiles"         test -f "$MD/p-expired.mobileprovision"
check "dry run names each profile"     zsh -c "grep -q 'would move to Trash: Notes Old' '$TMPD/dry.txt' && grep -q 'Notes Dev (replaced by a newer profile' '$TMPD/dry.txt' && ! grep -q 'Notes Store' '$TMPD/dry.txt'"
print n | "$BIN" clean profiles-stale > "$TMPD/confirm.txt" 2>&1
check "confirm names each profile"     zsh -c "grep -q 'moves to Trash: Notes Old' '$TMPD/confirm.txt' && grep -q 'Nothing changed' '$TMPD/confirm.txt'"
check "declining keeps profiles"       test -f "$MD/p-expired.mobileprovision"
# Profiles run unattended with --yes (schedules) never run careful targets.
mkdir -p "$HOME/.config/maclean"
print 'profile risky profiles-stale logs' > "$HOME/.config/maclean/config.zsh"
"$BIN" clean -p risky -y > "$TMPD/risky.txt" 2>&1
check "--yes profile skips careful"    zsh -c "grep -q 'skip profiles-stale' '$TMPD/risky.txt'"
check "--yes profile moved nothing"    test -f "$MD/p-expired.mobileprovision"
MACLEAN_NO_LAUNCHCTL=1 "$BIN" schedule weekly -p risky > "$TMPD/sched.txt" 2>&1
check "schedule warns about careful"   grep -q 'Skipped when scheduled: profiles-stale' "$TMPD/sched.txt"
MACLEAN_NO_LAUNCHCTL=1 "$BIN" schedule off >/dev/null 2>&1
rm -f "$HOME/.config/maclean/config.zsh"
"$BIN" clean profiles-stale -y >/dev/null 2>&1
check "expired profile moved"          test ! -e "$MD/p-expired.mobileprovision"
check "orphaned profile kept"          test -f "$MD/p-orphaned.mobileprovision"
check "teammate profile kept"          test -f "$MD/p-teammate.mobileprovision"
check "other team's profile kept"      test -f "$MD/p-mdm.mobileprovision"
check "superseded profile moved"       test ! -e "$MD/p-superseded.mobileprovision"
check "moved into the Trash"           test ${#${(f)"$(print -l $HOME/.Trash/p-(expired|orphaned|superseded|teammate|mdm)\ *.mobileprovision(N))"}} -eq 2
check "ok profile kept"                test -f "$MD/p-ok.mobileprovision"
check "expiring profile kept"          test -f "$MD/p-expiring.mobileprovision"
check "unreadable profile kept"        test -f "$MD/p-unreadable.mobileprovision"
check "UserData profiles kept"         test ${#${(f)"$(print -l $UD/*(N))"}} -eq 2
check "history records it"             grep -q profiles-stale "$HOME/.config/maclean/history.log"
check "still no forbidden calls"       test ! -e "$FIX/forbidden.log"

# ---- data contract when sourced (what the UI reads)
check "arrays filled when sourced"     zsh -c "
  emulate -R zsh; set -- help
  source <(sed '/^# ---* main --/,\$d' '$BIN') >/dev/null
  certs_collect
  (( \${#CERT_SHA1} == 9 && \${#CERT_STATUS} == 9 && \${#CERT_HINT} == 9 && \${#CERT_EXPIRES} == 9 )) || exit 1
  (( \${#PROF_PATH} == \${#PROF_STATUS} && \${#PROF_KB} == \${#PROF_PATH} && \${#PROF_MINE} == \${#PROF_PATH} && \${#PROF_PATH} == 9 )) || exit 1
  [[ \${CERT_EXPIRES[1]} == <-> && -n \$CERTS_PROBLEMS ]]"

# ---- demo mode: fake data only, no external calls
: > "$FIX/calls.log"
MACLEAN_DEMO=1 "$BIN" certs --json > "$TMPD/demo.json"; code=$?
check "demo JSON is valid"             /usr/bin/python3 -I -m json.tool "$TMPD/demo.json"
check "demo shows fake names"          q "$TMPD/demo.json" 'any("Jane Appleseed" in x["name"] for x in d["identities"])'
check "demo covers statuses"           q "$TMPD/demo.json" '{x["status"] for x in d["identities"] + d["profiles"]} >= {"ok","expired","expiring","no-key","not-apple","orphaned","superseded"}'
check "demo exits 3"                   test $code -eq 3
check "demo calls no binaries"         test ! -s "$FIX/calls.log"
check "demo human report"              zsh -c "MACLEAN_DEMO=1 '$BIN' certs | grep -q 'Jane Appleseed'"

# ---- doctor
check "doctor has code signing"        zsh -c "'$BIN' doctor 2>/dev/null | grep -q 'CODE SIGNING'"

print "\n$pass passed, $fail failed"
(( fail == 0 ))
