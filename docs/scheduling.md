# Scheduled cleaning

`maclean schedule` sets up a macOS LaunchAgent that cleans a profile for you and shows a notification with how much space it freed.

```sh
maclean schedule weekly              # every Monday at 11:00
maclean schedule daily               # every day at 11:00
maclean schedule monthly             # the 1st of every month at 11:00
maclean schedule weekly -p ios       # clean a different profile
maclean schedule status              # what's scheduled, and the last result
maclean schedule run                 # run it now
maclean schedule off                 # remove the schedule
```

## What it cleans

The `light` profile by default:

- DerivedData for projects not built in 30 days
- Device support for iOS versions not plugged in for 30 days
- SwiftUI Previews
- Unavailable simulators
- Logs older than 7 days
- Homebrew downloads
- A downloaded VS Code update
- Old Android build-tools

It never cleans caches you use every day, such as npm or Gradle. Those would only download again on your next build. It also never includes targets marked `!`: when a profile runs with `--yes`, as schedules do, its careful targets are skipped, and `maclean schedule` says which ones.

To schedule something else, pass `-p PROFILE`, or set `SCHEDULE_PROFILE` in `~/.config/maclean/config.zsh`. You can also make your own profile for it. See [configuration.md](configuration.md).

## Details

- The schedule file is `~/Library/LaunchAgents/io.github.abdelrahman-yasser-1.maclean.plist`.
- If the Mac is asleep at the scheduled time, macOS runs the job when it wakes up.
- Output goes to `~/.config/maclean/schedule.log`. Each target cleaned is also added to `history.log`.
- The job runs at low priority, so it doesn't slow down what you're doing.
- It runs the `maclean` that was on your `PATH` when you set the schedule. With Homebrew that's `/opt/homebrew/bin/maclean`, which keeps working across upgrades.
- Notifications come from Script Editor, because `maclean` uses `osascript`. If you don't see them, allow notifications for Script Editor in System Settings → Notifications.
