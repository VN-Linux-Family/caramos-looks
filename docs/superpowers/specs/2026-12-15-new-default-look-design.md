# New default look for CaramOS: ChromeOS layout, CaramOS colours

Status: approved by the owner on 15/12/2026 (memory `new-default-ui-chromeos`), with the answers below. Built in
caramos-looks in seven PRs (section 8); the CaramOS side waits (docs/caramos-side-todo.md). Unannounced until 1.6.0.
Mockups were rendered by the design agent (1920x1080, `gen.py`); they still say "Tùy biến": the app is **CaramOS Looks**.

## 0. Owner answers after the mockups (they win over everything below)

- **Menu button: the ORANGE khế** (CaramOS's own khế colours) inside the round button. The round plate takes the
  pill colour (`#d8e3db` light, `#2b322d` dark), not the accent: orange on green reads at 1.8:1.
- **Little orange**: only the khế, the focused/running-app mark on the shelf and the lunar mùng 1 / rằm days.
  Quick-settings tiles that are on stay **green**. Folders stay **blue** (Tela-circle, unchanged).
- **The 3 islands stay.** The new look's bar has a choice: **"Kệ liền"** (default) or **"3 đảo"** (option `style` of
  `taskbar/shelf`). "3 đảo" keeps the new colours and the date/status pills. The existing `taskbar/islands` module
  keeps working, and the old look is the preset **"CaramOS cổ điển"** (`caramos-classic`, `restore: true`).
- Names: the app is "CaramOS Looks" (never "Tùy biến"); no "máy này" anywhere. The new look is **"CaramOS"**
  (presets `caramos` light and `caramos-dark`), the old one **"CaramOS cổ điển"**; the first-login chooser shows
  CaramOS, CaramOS cổ điển, Windows, macOS.
- No "show desktop" button (Super+D stays). Trash and App Center stay on the desktop.
- Pinned apps for new machines: Firefox, Tệp, ONLYOFFICE, Zalo, App Center, Cài đặt.
- The invite (CaramOS side) only goes to people still on the old CaramOS look.
- Ships with CaramOS Looks in 1.6.0. Never tag or release caramos-looks without the owner.

## 0.1 Decisions made while building (the design agent's draft is changed by these)

- Working id `caramos2` is gone. Module ids: `windows/chromeos`, `taskbar/shelf`, `clock/clock` value `date-lunar`,
  `control-center/quick`, `start-menu/launcher`, `start-button/khe` picture `khe-circle`. Users never see the word
  ChromeOS: module names say "CaramOS".
- The window theme is ONE fork: `VN-Linux-Family/ChromeOS-theme` branch `caramos` holds the recoloured GTK 2/3/4
  (SCSS recoloured, CSS compiled with libsass = sassc's engine) and, under `src/caramos/`, the Cinnamon shell theme,
  metacity-1 and xfwm4 frames taken from vinceliuice's Fluent theme (same author, GPL-3.0) and recoloured by the
  fork's own `src/caramos/recolour.py`. `tools/packs.py` recipe `chromeos_gtk` only copies files, into
  `themes/caramos-light` and `themes/caramos-dark`.
- The status pill's time, the date pill's lunar date and the quick-settings layout live in patched copies made by
  CaramOS Looks (as the Tahoe Control Center and "Hôm nay"), so nothing waits for caramos-ota. CaramOS's own
  applets get the same later (docs/caramos-side-todo.md).
- The launcher is a new `look/launcher.js` loaded by the patched Cinnamenu copy (switch `caramos-launcher`), like
  launchpad.js. On Xfce the Whisker menu shows icons in a grid.

## 1. Intent

Users call today's look "cải lương, chắp vá". Today's screen mixes an orange khế circle, orange tiles and sliders, blue folders, a Mint-style
Nemo with a menu bar, floating islands, and a long "Thứ tư 13:07, 9 Tháng 12" clock. The new default reads as one system:

- one surface family (green-grey neutrals), one accent (forest green), one small orange touch;
- the ChromeOS layout people already know from school Chromebooks: shelf at the bottom, round menu button at the left, centred apps,
  a floating launcher, quick settings at the bottom right, pills for the date and the status;
- every CaramOS feature stays, only its place changes: Control Center tiles become quick settings, the lunar date sits in the date pill,
  Lotus (V) and Help stay at the right, Help last;
- no Google assets: no Google Sans, no Google logos, no ChromeOS wallpapers, and the word "ChromeOS" never shows to users.

## 2. Tokens (the build follows these)

| Token | Light | Dark | Use |
|---|---|---|---|
| accent | `#2b6a44` | `#327a50` | on tiles, slider fill, menu button, focus ring, caret |
| accent-soft | `#d6eadc` | `#244331` | selected rows, selected view button, open status pill |
| on-accent-soft | `#12402a` | `#cfe9d8` | text on accent-soft |
| orange | `#f9a825` | `#f9a825` | focused-app mark on the shelf, lunar mùng 1 / rằm marks; App Center's khế |
| shelf | `rgba(238,243,239,0.90)` | `rgba(22,26,23,0.88)` | shelf (no blur anywhere) |
| pill | `#d8e3db` | `#2b322d` | date and status pills, focused app plate |
| surface | `#f7f9f7` | `#1e2320` | launcher, quick settings, menus, calendar (opaque) |
| surface-2 | `#e7eee9` | `#2c332e` | off tiles, search field, round buttons |
| track | `#dfe7e1` | `#323a34` | slider track |
| titlebar | `#eef3ef` (back `#f6f8f6`) | `#262b27` (back `#212522`) | title bar + toolbar, one colour |
| window | `#ffffff` | `#1b1f1c` | window content |
| sidebar | `#f3f6f4` | `#212622` | sidebars |
| text / subtext | `#1a1f1b` / `#5a645d` | `#e9eee9` / `#a6b0a8` | |
| line | `rgba(0,0,0,0.08)` | `rgba(255,255,255,0.08)` | hairlines, 1 px ring around bubbles |

Contrast checked: white on accent 6.5:1 (light) and 5.2:1 (dark; `#3a855a` was 4.48, so dark moved to `#327a50`); subtext on surfaces
≥ 5.2:1. Orange on the light shelf is 1.8:1, so the focused state is carried by the pill plate and the orange mark is only a second cue.

Sizes:

| Part | Size |
|---|---|
| Shelf | 48 px, full width, bottom, 8 px side padding |
| Menu button | 36 px circle in the pill colour, the orange khế 32 px (owner, section 0; 22 px looked smaller than the apps) |
| Shelf apps | 32 px icons in 40 × 40 buttons, radius 12, 8 px apart; running = 4 × 4 subtext dot, focused = pill plate + 14 × 4 orange mark, 3 px under the icon |
| Pills | 32 px high, radius 16, padding 0 12, 4 px apart; status icons 16 px; text 13 px weight 500 |
| Date pill | `15/12` + subtext `7/11 âm`; tooltip "Thứ ba, 15 tháng 12 năm 2026. Âm lịch: mùng 7 tháng 11 năm Bính Ngọ"; mùng 1 and rằm in orange |
| Status pill | `14:05` + network, volume, battery; opens quick settings; accent-soft while open |
| Right zone order | tray (CopyQ, Flameshot…), Lotus V, date pill, status pill, Help (last) |
| Launcher | 624 × 656, radius 24, 8 px from the screen edge and the shelf; search 60 high; "Mở gần đây" row of 5; A–Z grid 5 columns, icons 48, cells 100 high, radius 16 hover |
| Quick settings | 420 wide, radius 24, padding 16, 12 px between blocks; header = battery pill + 4 round buttons 36 (Chụp màn hình, Cài đặt, Khóa, Tắt máy) |
| Tiles | 2 columns, 56 high, radius 28, 8 px gap; icon 20; title 13.3 px/600, subtitle 12 px; chevron when it has details |
| Sliders | 36 high, radius 18, icon inside the fill (Cinnamon), chevron for the device list |
| Windows | radius 12 (Muffin and xfwm4 frames round the top only; CSD apps all four), title bar 40, buttons 32 hit / 16 px glyph, 1.4 px lines, right side |
| Menus, popups | radius 12, rows 34 high, selection radius 17 |
| Font | Be Vietnam Pro 10 pt; 500 on the shelf, 600 for titles and tile names |
| Shadows | bubbles `0 18 48` + 1 px line; windows `0 16 40`; motion level Off drops them |

## 3. Parts and CaramOS Looks modules

caramos-looks main is 587a612. Working id for the new look below is `caramos2`; users see it as "CaramOS", the old one as "CaramOS cổ điển".

| Part | Module today | Change |
|---|---|---|
| Window theme + shell palette | `windows/caramos` (Cinnamon-Delight), `windows/fluent`, `windows/mactahoe` | **New module** `windows/caramos2`: GTK 3/4 from the ChromeOS-theme fork recoloured to the tokens, frames (metacity-1, xfwm4) from the Fluent fork's round variant recoloured, `palette` = tokens, new `shadow` value. `apply.py` sets `org.cinnamon.theme` to the same name as the GTK theme, so the pack is one theme folder per variant: `gtk-3.0`/`gtk-4.0` (ChromeOS fork), `cinnamon/` (Fluent fork's shell theme recoloured; menus, OSD, notifications, alt-tab, tooltips) with module CSS on top (`.caramos-look` prefix), `metacity-1` and `xfwm4` (Fluent round frames recoloured). |
| Shelf | `taskbar/bar` (height 36–64, icon 16–32, align, radius, indicator pill/dot/none, colour) | **New module** `taskbar/shelf`, built from `bar`'s generator: right-zone order above, pill CSS for clock and Control Center buttons, focused plate + orange mark (new indicator), no show-desktop by default. Fits GWL's hard 32 px icon / 40 px item. Options kept: icon size, align, autohide, colour, gap. |
| Menu button | `start-button/khe` (`icon` image choices, `size`) | **New option value** `circle` (white khế on an accent circle, follows Sáng/Tối). |
| Launcher | `start-menu/cinnamenu`, `win11` (winstart.js), `launchpad` (launchpad.js) | **New module** `start-menu/launcher`: bubble panel in the patched Cinnamenu copy, reusing launchpad.js (grid, keys, paging) and winstart.js (search groups, Lotus preedit, Gtk.RecentManager). No power buttons: they live in quick settings. |
| Quick settings | `control-center/caramos`, `win11`, `tahoe` (patched CC copy, `_caramosTahoe`) | **New module** `control-center/quick`: header row, pill tiles, thick sliders, date + lunar footer; same patched-copy route as tahoe on Cinnamon, CSS on Xfce. The "CaramOS Looks" tile (CaramOS #131) stays the last tile. Accent picker moves into the Chế độ tối tile's details. |
| Date pill | `clock/clock` (`format` caramos / %H:%M / …) | **New option value** `date-lunar` (date only + lunar). The calendar popup keeps the CARAMOS_LUNAR month view. |
| Status pill | none | **CaramOS change**: the CC panel button shows the time (option in both CC applets). |
| Hôm nay | `today/today` | `today/none` (the lunar date moved to the date pill). |
| Top bar | `topbar/none` | unchanged. |
| Icons | `icons/caramos` (Tela-circle light/dark) | unchanged. Owner may want green folders (section 9). |
| Cursor | `cursor/bibata` | unchanged. |
| Wallpaper | `wallpaper/picture` (files from the R2 set) | **New option** for CaramOS's own pictures in `/usr/share/backgrounds/CaramOS/` (Sage Mist light, Indigo Night dark), so nothing is downloaded. |
| Files | `files/caramos` (no options) | Unchanged: every look that is not the restore preset already hides Nemo's menu bar (`apply.py`). A `files/caramos2` gtk.css only if the sidebar pill needs more than the GTK theme gives. |
| Motion | machine level (`motion.py`) | unchanged; Off also drops bubble shadows. |
| Preset | `presets/caramos.json` (restore) | `caramos` becomes the new look; today's becomes `caramos-classic` ("CaramOS cổ điển", `restore: true`); first-run cards: CaramOS (new), Windows, macOS. |

## 4. CaramOS repo changes

1. **ISO default.** The system defaults themselves become the new look, so a new account is right before any script runs:
   `config/includes.chroot/usr/share/glib-2.0/schemas/99_caramos.gschema.override` (panel height 48, enabled-applets order, theme names,
   button layout, wallpaper Sage Mist), `/etc/xdg/caramos-xfce` xfconf (panel, whisker, docklike, clock, xfwm4 theme),
   `caramos-theme-apply` retired or reduced, `build.sh` checks updated.
2. **First login without downloads.** The look's packs (GTK theme light/dark, frames) ship inside `caramos-ota` next to the synced
   CaramOS Looks (`tools/sync-customize.sh`), estimated under 1.5 MB compressed; Tela-circle, Bibata, Be Vietnam Pro and the wallpapers are
   already on the ISO. At first login `engine.py adopt caramos` records the look in `active.json` (no apply, no download), so the guards,
   Sáng/Tối through `variant`, undo and self-repair all work from day one. The first-run chooser still opens for new accounts.
3. **Invite for existing machines.** One login-step migration (Cinnamon and Xfce): only accounts with no `active.json`, no
   `/etc/caramos/look/system.json`, not a lab or live session. One notification, once: "CaramOS có giao diện mới. Bạn muốn thử không?"
   with "Thử" (applies with the existing 15 s "Giữ giao diện này?" and Hoàn tác) and "Để sau". CaramOS Looks shows the new look first
   in Chọn nhanh. The Update Center note for the release says the same in one line.
4. **Migrations must skip the new look.** The guard from #131 (`caramos_ota_update/look.py`: `user_has_custom_look`,
   `unless_custom_look`, `FIRST_WITH_LOOKS`) covers it because the new look writes `active.json`. Extra work: audit every per-user
   migration that touches panels, applets, themes, Nemo desktop or xfconf panel XML (help applet append, panel CSS, round menus, Nemo
   actions, Xfce panel fixes), and add one golden test: run every login-step migration on a profile with the new look and assert no
   LOOK key changes.
5. **Control Center applets.** Cinnamon `caramos-control-center@caramos` and Xfce `caramos_xfce_cc`: time label in the button,
   date-only clock with lunar text (`lunar.vietnamese_day_and_month` exists on Xfce), hooks the `quick` layout needs.
6. **DESIGN.md**: add the tokens table; apps keep libadwaita with the accent set to the new green.

## 5. Xfce mapping

| Part | Xfce piece | How close |
|---|---|---|
| Shelf | xfce4-panel panel-1, 48 px, bottom | Same colours. Translucency needs the xfwm4 compositor; without it the shelf is solid `#eef3ef` / `#161a17`. |
| Centred apps | docklike between two expanding separators | xfce4-panel has no centre zone: apps sit in the middle of the free space, about half the right zone's width left of true centre (visible in mockups 07–10). |
| Menu button | Whisker button, khế image, CSS radius 18 | Same. |
| Launcher | Whisker menu, icon view, search on top, Recently Used first | Close, not equal: no "Mở gần đây" row, list categories stay; round corners only with compositor and opacity < 100. |
| Pills | GTK CSS on the clock and CC plugin buttons | Same. |
| Quick settings | `caramos_xfce_cc` popup restyle (GTK 3) | Close: pill tiles and 36 px troughs work in GTK CSS; slider icons sit outside the trough; radius 20 needs the compositor. |
| Windows | xfwm4 frames (Fluent round fork, recoloured) | Top corners 10 px, bottom square, xfwm4's own shadows. |
| Lotus, Help, tray | systray, `caramos-help` plugin | Same order. Lotus V colour follows the bar (looks #54). |

No new process on Xfce; everything is theme, xfconf and CSS.

## 6. Licences

| Piece | Licence | Use |
|---|---|---|
| vinceliuice/ChromeOS-theme | GPL-3.0 (GitHub API, last push 2023-01-13) | Fork to VN-Linux-Family/ChromeOS-theme, branch `caramos`: `$primary` and surfaces recoloured, CSS compiled with sassc and assets re-rendered in the fork (packs.py only copies files), gnome-shell/plank/firefox dropped, logo scan for Google marks. Ships no Cinnamon, metacity or xfwm4 parts. |
| vinceliuice/Fluent-gtk-theme | GPL-3.0, already forked | Cinnamon shell theme, metacity-1 and xfwm4 round frames, recoloured. |
| Tela-circle-icon-theme | GPL-3.0 | already on the ISO. |
| Cinnamon-Delight | GPL-3.0 (Mint-Y lineage; confirm at build) | stays only for "CaramOS cổ điển". |
| Bibata | GPL-3.0 | unchanged. |
| Be Vietnam Pro | OFL-1.1 | unchanged. |
| Khế logo, Sage Mist, Indigo Night | CaramOS's own | unchanged. |

caramos-looks is GPL-3.0, so the recoloured themes stay GPL-3.0 with credits in `catalog/` and the About dialog.

## 7. Risks

- **Weak machines.** No blur, opaque bubbles, no looping animation, no new resident process; launcher reuses the measured launchpad code
  (9/12: Cinnamon RSS 250 MB CaramOS vs 262 MB macOS look). St box-shadows cost on llvmpipe: motion Off drops them. Measure RSS and idle
  CPU on the 2-thread/4 GiB VM before merge, Cinnamon and Xfce.
- **Offline first login.** Everything the default needs is on the ISO; only Windows/macOS looks still download. Test with the network
  unplugged on both editions.
- **1.6.0 coupling.** The new look needs CaramOS Looks (#131, still draft) in the product. Shipping both in 1.6.0 makes 1.6.0 large;
  any slip of #131 slips the new look.
- **Patched copies.** The launcher and quick settings run as patched copies of Cinnamenu and the CC (as win11/tahoe do). An update of
  either applet drops the copy until `engine.py refresh` remakes it; for the default look, the CC side may be better inside the real applet.
- **Frames.** Muffin ignores metacity draw ops for bottom corners and left titles; xfwm4 the same. Windows keep square bottoms.
- **Upstream theme is dormant** (2023). We own the fork; GTK 3 is stable, libadwaita apps ignore it anyway.
- **Migrations.** Older migrations that append applets or rewrite panels could undo the shelf on existing accounts that accept the
  invite later; the golden test in 4.4 is the guard.
- **Muscle memory.** Show-desktop button and the long clock go away by default; Super+D and the clock tooltip remain.

## 8. Build order (PRs)

caramos-looks:
1. Fork ChromeOS-theme, recolour, compile, logo scan; catalog entry + packs recipe that joins it with the recoloured Fluent shell theme and frames into `caramos-<name>-light/dark`. 2 PRs (fork + looks).
2. `windows/caramos2` module + Cinnamon shell CSS from the tokens.
3. `taskbar/shelf` module, Cinnamon and Xfce; `start-button/khe` value `circle`.
4. `clock` value `date-lunar`; wallpaper option for system pictures.
5. `control-center/quick`, Cinnamon (patched copy) and Xfce (CSS).
6. `start-menu/launcher` (Cinnamon), Whisker icon-view mapping (Xfce).
7. Presets: `caramos` = new look, `caramos-classic`; first-run cards and previews; schema; tests for every option value.

CaramOS:
8. CC applets: time in the button, date-only clock with lunar, hooks for `quick` (Cinnamon + Xfce).
9. Sync Looks + ship the default packs inside caramos-ota; `engine.py adopt` at first login.
10. ISO defaults (gschema override, caramos-xfce xfconf, build checks).
11. Migration audit + golden test.
12. Invite migration + notification + Update Center line.
13. DESIGN.md tokens, README screenshots.

Then three re-check rounds on fresh latest-release VMs, both editions, Full HD and 1366x768, weak-VM measurements.

## 9. Owner decisions

- Release: new look in 1.6.0 together with CaramOS Looks, or Looks first (1.6.0) and the new default in 1.6.x/1.7.0.
- Menu button: white khế on a green circle (mockups; App Center keeps the orange khế, so no two identical icons on the shelf) or the
  orange khế circle as today.
- Invite also for accounts that picked Windows/macOS looks, or only for accounts still on the old CaramOS look (my default: only those).
- Show-desktop button off by default (mockups) or kept.
- Desktop icons (Thùng rác, App Center) kept (mockups) or none, as ChromeOS.
- Folders: Tela blue (mockups) or a green folder variant to match the accent (+ a small partial icon theme).
- Pinned apps on the shelf for new installs (mockups show an example: Firefox, Tệp, ONLYOFFICE, Zalo, App Center, Cài đặt).
- Whether "CaramOS cổ điển" appears in the first-login chooser (my default: no, only inside CaramOS Looks).
