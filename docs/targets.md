# Targets

Each target has an ID you can pass to `maclean clean`. Run `maclean list` to see them on your Mac. Targets whose tool isn't installed are marked there and hidden in the picker.

Targets marked **!** remove data, not just caches. `a` in the picker never selects them, so you have to pick them yourself.

## Xcode

| ID | What | Command | After cleaning |
|---|---|---|---|
| `derived` | DerivedData | `rm -rf ~/Library/Developer/Xcode/DerivedData/*` | The next build starts from scratch and Swift packages download again. |
| `previews` | SwiftUI Previews | `rm -rf ~/Library/Developer/Xcode/UserData/Previews/*` | Previews rebuild. |
| `devsupport` | Device support files | `rm -rf ~/Library/Developer/Xcode/*" DeviceSupport"/*` | Re-created when you plug a device in, which takes a few minutes. |
| `swiftpm` | Swift Package cache | `rm -rf ~/Library/Caches/org.swift.swiftpm/*` | Packages download again. |
| `pods` | CocoaPods cache | `pod cache clean --all` | Pods download again on `pod install`. |

## Simulators

| ID | What | Command | After cleaning |
|---|---|---|---|
| `sim-old` | Unavailable simulators | `xcrun simctl delete unavailable` | Removes simulators for iOS versions you no longer have installed. |
| `sim-erase` **!** | Erase all simulators | `xcrun simctl shutdown all; xcrun simctl erase all` | Keeps every device but removes its installed apps and data. Frees less than the size shown, because simulators share files with the runtime. |

To remove a whole iOS runtime, use Xcode → Settings → Components (called Platforms in older Xcode versions).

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

| ID | What | Command |
|---|---|---|
| `gradle` | Gradle caches and wrapper downloads | Stops Gradle daemons, then `rm -rf ~/.gradle/caches ~/.gradle/wrapper/dists` |

Android emulators (`~/.android/avd`) are not a target, because they hold your data. Delete them in Android Studio → Device Manager.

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
