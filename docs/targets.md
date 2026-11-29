# Targets

Each target has an ID you can pass to `maclean clean`. Run `maclean list` to see them on your Mac. Targets whose tool isn't installed are marked there and hidden in the app's Clean up list.

Targets marked **!** remove data, not just caches. `a` in the app, the `all-safe` profile and schedules never select them, so you have to pick them yourself.

**Age-based targets** use 30 days by default. Change it for one run with `-o DAYS` (for example `maclean clean derived-old -o 14`), or for good with `AGE_DAYS=14` in `~/.config/maclean/config.zsh`.

## Xcode

| ID | What | Command | After cleaning |
|---|---|---|---|
| `derived` | DerivedData for all projects | `rm -rf ~/Library/Developer/Xcode/DerivedData/*` | Every project builds from scratch. |
| `derived-old` | DerivedData for projects not built in 30 days | Removes those project folders | Projects you're working on keep their build. It uses the newest date of the folder, its `info.plist` and its `Logs/Build`. |
| `previews` | SwiftUI Previews | `rm -rf ~/Library/Developer/Xcode/UserData/Previews/*` | Previews rebuild. |
| `devsupport` | All device support files | `rm -rf ~/Library/Developer/Xcode/*" DeviceSupport"/*` | Re-created when you plug a device in, which takes a few minutes. |
| `devsupport-old` | Device support for iOS versions not plugged in for 30 days | Removes those version folders | Your current devices keep theirs. |
| `swiftpm` | Swift Package cache | `rm -rf ~/Library/Caches/org.swift.swiftpm/*` | Packages download again. |
| `pods` | CocoaPods cache | `pod cache clean --all` | Pods download again on `pod install`. |

## Simulators

| ID | What | Command | After cleaning |
|---|---|---|---|
| `sim-old` | Unavailable simulators | `xcrun simctl delete unavailable` | Removes simulators for iOS versions you no longer have. |
| `sim-stale` **!** | Simulators not used in 30 days | `xcrun simctl delete <those devices>` | Removes the devices and their apps. Booted simulators are never touched. Recreate devices in Xcode → Window → Devices and Simulators. |
| `sim-erase` **!** | Erase all simulators | `xcrun simctl shutdown all; xcrun simctl erase all` | Keeps every device but removes its apps and data. Frees less than the size shown, because simulators share files with the runtime. |
| `runtime-ios-18.0` and similar **!** | One target per installed simulator runtime, with when it was last used | `xcrun simctl runtime delete <id>` | Each is 5 to 10 GB. Download one again in Xcode → Settings → Components. |

## JavaScript

| ID | What | Command |
|---|---|---|
| `npm` | npm cache | `npm cache clean --force` |
| `yarn` | Yarn cache (v1 and Berry) | `rm -rf ~/Library/Caches/Yarn/* ~/.yarn/berry/cache/*` |
| `pnpm` | pnpm store, unused packages only | `pnpm store prune` |
| `bun` | Bun cache | `rm -rf ~/.bun/install/cache/* ~/Library/Caches/bun/*` |
| `react-native` | React Native, DotSlash (Hermes) and Sentry downloads | `rm -rf ~/Library/Caches/{ReactNative,dotslash,sentry-react-native}` |
| `browsers` | Playwright and Puppeteer test browsers | `rm -rf ~/Library/Caches/ms-playwright ~/.cache/puppeteer` |

## Android and Java

The Android SDK is found at `$ANDROID_HOME`, then `$ANDROID_SDK_ROOT`, then `~/Library/Android/sdk`.

| ID | What | Command |
|---|---|---|
| `gradle` | Gradle caches and wrapper downloads | Stops Gradle daemons, then `rm -rf ~/.gradle/caches ~/.gradle/wrapper/dists` |
| `android-build-tools-old` | Every build-tools version except the newest | `rm -rf <sdk>/build-tools/<old versions>` |
| `android-ndk-old` **!** | Every NDK version except the newest | `rm -rf <sdk>/ndk/<old versions>`. A project that pins an older `ndkVersion` downloads it again. |
| `android-images` **!** | System images that no emulator in `~/.android/avd` uses | `rm -rf <those images>`. Download one again in Android Studio → SDK Manager. |

Android emulators themselves are not a target, because they hold your data. Delete them in Android Studio → Device Manager.

## Python

| ID | What | Command |
|---|---|---|
| `uv` | uv cache | `uv cache clean` |
| `pip` | pip cache | `pip3 cache purge` |

## Other tools

| ID | What | Command |
|---|---|---|
| `brew` | Homebrew downloads and old versions | `brew cleanup --prune=all` |
| `cargo` | Rust crate downloads | `rm -rf ~/.cargo/registry/cache/*` |
| `go` | Go build cache | `go clean -cache` |
| `docker` **!** | Stopped containers, unused networks, dangling images | `docker system prune -f` (Docker must be running) |

## Certificates and profiles

| ID | What | Command | After cleaning |
|---|---|---|---|
| `profiles-stale` **!** | Your provisioning profiles (team matches a certificate on this Mac) that are expired or superseded (a newer, working profile with the same name, team and app ID exists), in `~/Library/MobileDevice/Provisioning Profiles` and `~/Library/Developer/Xcode/UserData/Provisioning Profiles` | Moves those files to the Trash | Download a profile again in Xcode, or let automatic signing fetch it. Orphaned, expiring and unreadable profiles, and other teams' profiles, are kept. |

Certificates and private keys are never removed. `maclean certs` reports what is wrong with them and what to do. See [certificates.md](certificates.md).

## Apps

| ID | What | Command |
|---|---|---|
| `vscode-update` | A VS Code update that is downloaded but not installed | `rm -rf ~/Library/Caches/com.microsoft.VSCode.ShipIt/update.*` |

Usually it's better to click **Restart to Update** in VS Code. That installs the update and removes the download.

## System

| ID | What | Command |
|---|---|---|
| `logs` | Log files older than 7 days in `~/Library/Logs` | `find ~/Library/Logs -type f -mtime +7 -delete` |
| `trash` **!** | Empty the Trash | `rm -rf ~/.Trash/*` (permanent) |

Emptying the Trash may need Full Disk Access for your terminal app: System Settings → Privacy & Security → Full Disk Access.

## Not cleaned, but reported by `maclean doctor`

Xcode archives, iPhone and iPad backups, Time Machine local snapshots, files in Downloads older than 90 days, and files over 2 GB in Downloads, Desktop, Documents and Movies. These are often big, but only you can decide whether you still need them.
