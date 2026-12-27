# WakePulse

Shared music alarms for Home Assistant. Tap your HomePulse clock to see the next alarm, scroll hours and minutes, choose weekdays, speaker, track or playlist, and set volume or a 45-second fade. English and Danish.

![WakePulse alarm editor](https://github.com/direhawks/wakepulse/releases/latest/download/wakepulse.png)

### Setup

1. Add `direhawks/wakepulse` as a custom **Integration** in HACS. Install, restart Home Assistant, then add **WakePulse** in Devices & services. Reload the dashboard.
2. In HomePulse 1.13 or later, select **Open WakePulse** for the clock tap. In 1.12, set the clock's tap action to **Navigate** and the path to `/wakepulse`. Keep your hold action.
3. Pick a Music Assistant player that supports browsing, then choose music from its library. **Play** starts actual playback at the selected volume. Use **Stop** to end it.

Once is the default. Recurring starts with all weekdays selected. HomePulse 1.14+ shows an optional yellow icon while any alarm is enabled. Times follow Home Assistant's time zone. Missing DST minutes are skipped. Alarms missed by a minute or more are skipped. Administrators share the schedule. Avoid overlapping alarms on one player. Recreate existing YAML alarms manually and disable duplicates.
