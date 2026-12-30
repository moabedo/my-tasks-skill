# Prayer tracker (optional)

Off by default. Offer it only when the person asks for it or talks about tracking their prayers. Never assume anyone's religion from their name, language or city. What they tick is private: never repeat it in another chat, message or task.

## What it adds to the page
- The five prayers with today's times and the time left to the next one. First tap: prayed in congregation. Second tap: alone. Third tap: not done.
- The sunnah prayers before and after each prayer, the night prayer with the start of the last third of the night, and a daily Quran reading.
- The last 7 days.

## They already have a page
Add it as an update and lose nothing. Read their live page first. If it is the unchanged template, take the new `assets/page.html` and carry over their `EDIT` lines. If they changed more, add only the prayer parts to their own page: the `.prb` to `.pwk` styles, the `prb` and `pwk` blocks, the words in both languages, `PRAYER`, `SHEET`, the code from `const PT` to `setInterval(drawPray`, the call in `applyL` and the `prayers` listener. Update the same artifact, never a second one. Tasks stay in the database as they are.

## Turn it on
1. Ask for their city, and which prayer app or mosque timetable they follow.
2. In `assets/page.html` change the line `const PRAYER=null;` marked `EDIT`:
   `{lat, lon, tz, fajr, isha, asr}`. Use the centre of the city, never a home address. `tz` is a name such as `Asia/Riyadh`. `asr` is 1, or 2 for the Hanafi school.

   | Method | fajr | isha |
   |---|---|---|
   | Muslim World League | 18 | 17 |
   | Egyptian | 19.5 | 17.5 |
   | Karachi | 18 | 18 |
   | ISNA (North America) | 15 | 15 |

   Umm al-Qura sets Isha at a fixed time after Maghrib, which the page can't do. Say so if they follow it.
3. Compare today's five times with their app before you say it is ready. A minute of difference is rounding. More than 2 minutes means a wrong method, city or time zone.
4. The sunnah prayers are in `SN` as `[before, after]`. Change them, or remove a line, if they follow something else.

Far north or south, in summer, the sun may never reach the Fajr or Isha angle. The times are then only a rough guess: tell the person to follow their mosque.

Days are saved in the page's own database as `prayers/<date>`: `{date, done}`. The night after midnight counts for the day that it started on, until Dhuhr.

## iPhone widget (also optional)
It needs a chat with a skill that builds iPhone widgets, the Claude app on iOS 26.4 or later, and Google Sheets connected in Claude. The template in `assets/prayer-widget/` has Arabic words and reads from right to left. For another language translate the words and check each size again.

A widget can't reach the page's database, so one small private sheet carries the ticks:

| Cells | Written by | Holds |
|---|---|---|
| A1:B7 | the page | one row a day: `d2026-01-31` and the ticked words, `-` when none |
| C1 | the page | `s` and the time of the last widget tick that it took in |
| D1 | the widget | its own ticks, as `day/item/value/time` |

1. Ask before you create the sheet. Name it "Prayer ticks" and share it with nobody. Read and write only this sheet.
2. Put its id into `SHEET` in the page and in `widget.js`, and the same `PRAYER` values into both.
3. Add to the page's capabilities: `"mcp":{"servers":[{"server":"Google Sheets","tools":["update_values","get_values"]}]}`. Without the widget leave `mcp` out.
4. Build the widget from the two template files with the widget skill, and follow all its checks. It adds its own fields to `widget.json`.
5. The person opens the widget in the Claude app and allows Google Sheets, then opens the page, ticks something, and allows it there too.
6. Test both ways: tick on the page, refresh the widget. Then tick on the widget, open the page.

Tell the person:
- The page takes in the widget's ticks while it is open. Open it at least once a week.
- The widget asks for new data about every 15 to 60 minutes. Its refresh arrow does it at once.
- A widget with a connector can't open a claude.ai page, so a tap on it ticks and doesn't open the page.
