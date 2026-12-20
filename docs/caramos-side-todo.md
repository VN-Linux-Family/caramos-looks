# New default look: what the CaramOS side still has to do

CaramOS Looks has the new look "CaramOS" (presets `caramos`, `caramos-dark`) and the old one as "CaramOS cổ điển"
(`caramos-classic`, `restore: true`), PRs from #91 on. Nothing below is in caramos-looks: each item is a change to
the CaramOS repo (caramos-ota, the ISO build), for after the owner's release decision (spec section 9). Until then
nobody gets the new look unless they pick it in CaramOS Looks.

## Shipping the look

1. **Ship the packs.** *Done on #131's branch: `tools/sync-customize.sh` builds them into `/usr/share/themes`,
   marked `packaged` (`download.PACKAGED`), so CaramOS Looks never downloads them again.* The new look needs `themes/caramos-light` and `themes/caramos-dark` (the ChromeOS-theme fork's
   pack, `tools/packs.py` recipe `chromeos_gtk`) and, since 20/12 (the owner chose the Windows look's pointer for it),
   `icons/caramos-fluent-cursors` (recipe `fluent_icons`). caramos-ota must carry them, as it carries the other default
   packs, so the look applies offline on a fresh install. **Left:** `tools/sync-customize.sh` on #131's branch must
   ship `caramos-fluent-cursors` too.
2. **Sync CaramOS Looks into caramos-ota** (PR #131 holds the synced copy). The ids changed:
   - `caramos` is now the new look and `caramos-classic` the old one. `caramos-restore-look` (Xfce) and its tests call
     `engine.py preset caramos`. To restore the old look they must call `preset caramos-classic`, or `engine.py restore`.
   - The Xfce Control Center's `look()`, the custom-look guard and their tests read `{"preset": "caramos", "restore":
     true}` as "CaramOS's own look". Records written before this change still say that, and `engine.classic()` maps
     them to `caramos-classic`. New records say `caramos-classic`, so these checks must accept both ids.
3. *Done on #131's branch: `caramos-restore-look` calls `preset caramos-classic`, or the account's own new look
   again.* **"Về mặc định CaramOS" restores the classic look** (the `restore` preset) for now. That stays right until the ISO
   default changes (item 4). After that, it should restore whatever the ISO default is.
4. *Done on #131's branch, by the first-login path of item 5 instead of a gschema override: a new account gets
   `preset caramos-dark --partial` offline at once (verified 16/12 on fresh accounts, Cinnamon and Xfce, network cut).
   Left: the classic desktop shows for 5–7 s before the chooser applies the look; an override equal to the look
   would hide that.* **ISO default.** New installs get the new look in its dark half, as ChromeOS (owner, 15/12): a gschema
   override (Cinnamon) and caramos-xfce xfconf (Xfce) equal to what `engine.py preset caramos-dark` writes, plus a build check that both stay equal (spec section 8,
   item 10).
5. *Done (CaramOS Looks `firstrun.first_pick` and the skel mark `first-run`): the chooser opens once with CaramOS and
   "Tối" picked, the look already applied; then Driver Check, App Center and its tip, one at a time.* **First login.** `first_run_wanted` returns False when the active record is not a `restore` one. After
   `engine.py adopt` writes the new default as the active look, the chooser must still show once. It offers
   CaramOS, CaramOS cổ điển, Windows and macOS, with CaramOS and "Tối" picked for a new account (light stays one
   click away).
6. *Done on #131's branch: migration `20261216100000_invite_to_new_look` leaves the first-run mark `invite`
   (`engine.INVITE`), and the chooser opens once as "CaramOS có giao diện mới" with the look in use kept.*
   **Invite only classic users.** The migration that invites old machines to the new look offers it only to accounts
   still on the old CaramOS look (`caramos-classic` or an old `caramos` restore record). It does not offer it to
   accounts that picked Windows, macOS or their own look. Add a notification and a line in the Update Center.
7. *Done 16/12: no migration reads `caramos-look-a/b` or the old ids; the ones after CaramOS Looks are system-wide or
   guarded by `user_has_custom_look`; the ISO runs migrations with no accounts, so new installs are never invited;
   the invite leaves a stamp (`invited`) so a re-run never invites twice (#131, 1122295).* **Migration audit.** Every migration that writes panel, theme or applet settings must skip accounts on a
   CaramOS Looks look (the custom-look guard). Re-check them all against the new module ids and against
   `caramos-look-a/b` (Xfce theme layer).

## Control Center (caramos-ota)

The Xfce Control Center is C since CaramOS PR #192 (`packages/xfce4-caramos-plugin`, plugin 2.0.0, inside the
panel); the Python popup is gone, so the Xfce items below point at the C files.

8. **Accent "theo chủ đề" for the new theme.**
   - Cinnamon: the applet maps a GTK theme without a colour word to orange. CaramOS Looks' quick copy now returns
     green for `caramos-light/dark`; the applet itself needs the same rule.
   - Xfce: `cc_accent_for_theme()` (`src/control-center/cc-text.c`) gets the theme name that `cc-appearance.c` reads
     from `/Net/ThemeName`. On Xfce that name is the Looks layer (`caramos-look-a` or `caramos-look-b`), so the accent
     tile says "Orange · from the theme". It should read the layer's real theme (the layer's `index.theme`, or the
     Looks active record), and give green for `caramos-light/dark`.
9. **Xfce "Dark mode" tile.** `theme_is_dark()` in `cc-appearance.c` looks for "-dark" in `/Net/ThemeName`. The layer
   name never has it, so the tile says "Disabled" under a dark look. It needs the same fix as item 8.
10. *Spec handed to the C plugin's agent (16/12) for items 8–14 on Xfce: the plugin reads the Looks active record
    (`~/.config/caramos/look/active.json`: `restore`, `variant`, `control-center`, `clock`) as the old Python Control
    Center did, so no new xfconf setting is needed.* **Xfce quick-settings layout.** The popup (`cc-popup.c`) packs the sliders above the tiles and has no date line.
    The new look (mockups 09, 10) has the tiles first, then the sliders, then the date and the lunar date
    (`cc_lunar_text()` in `cc-lunar.c` already makes the words). A GTK stylesheet cannot reorder widgets or add a
    label, so the plugin needs a layout switch: an xfconf setting that CaramOS Looks turns on, as
    `control-center/quick` does on Cinnamon with its patched copy.
11. **Native Cinnamon applets.** Today the status pill's time, the date pill with the lunar date (`clock` value
    `date-lunar`) and the quick-settings layout live in patched copies that CaramOS Looks makes. They should become
    options of CaramOS's own Control Center and calendar applets, so updates of those applets keep working.
12. **Xfce date pill with the lunar date.** The Xfce clock is the plugin's (`cc-panelclock.c`; its tooltip in
    `cc-clock.c` already has the lunar line). The pill needs the `date-lunar` format ("15/12 7/11 âm"), and its
    calendar (`cc-calendar.c`, which already marks mùng 1 and rằm) the lunar block at the bottom.
13. **See-through quick settings on Xfce.** CaramOS Looks draws the popup's card see-through (`QSURFACE`, as on
    Cinnamon). That needs xfwm4's compositor: `cc-popupbase.c` takes the RGBA visual, and without a compositor the
    corners and the card come out over black. The popup window should get the class `caramos-cc-solid` when
    `gdk_screen_is_composited()` is false (and again on `composited-changed`); Looks' gtk.css then fills the card with
    the solid colour (`QSOLID`).
14. *Cinnamon done (#107: 8 px from the edge and above the bar); Xfce is in the C plugin's spec.* **Popup gap.** Mockups 05 and 06 leave 8 px between the quick-settings popup and the screen edge. Cinnamon's
    applet has `POPUP_EDGE_MARGIN` 0; the Xfce plugin's `CC_POPUP_EDGE` (`cc-popupbase.h`) is 4.

## Start menus

15. *Done on #131's branch: migration `20261216100100_start_menu_caramos_first` (Cinnamenu 5.8; an order the account
    saved that differs only in where CaramOS is gets the new one too), checked by the ISO build.* **CaramOS's folder
    first in the classic menu.** The looks' own menus (launcher, Launchpad, Windows 11 Start) put
    the "CaramOS" group first (`look/menugroups.js`). The classic menu is the system Cinnamenu, which sorts its
    groups by name (`_initAppCategories`), so "CaramOS" comes third in Vietnamese. caramos-ota already patches that
    Cinnamenu (migration `20261203100000_start_menu_search`); a migration and the ISO hook should give the `CaramOS`
    menu id rank 0 in that sort.
16. *Done on #131's branch: `caramos-order.menu` in `/etc/xdg/caramos-xfce/menus/applications-merged` (the Xfce
    session only), `sort-categories=false` in the ISO's `whiskermenu-1.rc`, migration
    `20261216100200_whisker_caramos_first` for computers installed before.* **Whisker (Xfce).** Whisker 2.8.3 sorts its groups by name unless its `/sort-categories` is off; then they
    follow the menu's `<Layout>`. The CaramOS look turns it off and writes a merged menu of the account's own
    (`xfce.MENU_ORDER`: CaramOS first, Settings last). CaramOS's own Whisker (the classic look) still sorts by name,
    "CaramOS" second after "Accessories"; the same two lines in caramos-xfce's `whiskermenu-1.rc` and
    `caramos.menu` would put it first there too.
17. *Done on #131's branch.* **Phòng máy in Giáo dục (owner, 15/12).** `caramos.menu` names `caramos-lab.desktop`, so Phòng máy sits in the
    CaramOS folder as well as in Giáo dục (its own `Categories=Education;`). It should be in Giáo dục only: drop the
    line, and let `test_start_menu_caramos_folder` know that app stays out.

18. *Done on #131's branch: none of the three names is taken (System is "Công cụ hệ thống", Xfce's Settings is
    "Settings").* **Clearer group names (coordinator, 15/12).** Mint's Vietnamese names read oddly next to the mockups: "Bổ trợ"
    becomes "Phụ kiện", "Tùy thích" "Cài đặt", "Quản lý" "Quản trị", in every Start menu at once. caramos.menu can
    give those groups a `<Directory>` of caramos-ota's own (a merged `<Menu>` with the same `<Name>` takes the last
    `<Directory>`), so no file of another package is replaced. Also done there (15/12): every group of the Xfce menu
    in Vietnamese (Xfce's .directory files have none: Ubuntu moves it to language packs), and Mint's "Âm thanh và
    Ảnh động" is "Âm thanh và video" on both editions.

19. **Xfce apps still in English in a Vietnamese session (15/12).** About 38 menu entries have no Vietnamese name
    anywhere: no `Name[vi]` and no gettext domain that GLib could read. They include xfce4-settings' Display,
    Keyboard, Mouse and Touchpad, Appearance, Desktop, Accessibility, Color Profiles, Default Applications, Settings
    Editor and Settings Manager, and also Application Finder, Xfce Terminal, pavucontrol, blueman, Printers, Disks,
    Disk Usage Analyzer, Fonts, Passwords and Keys, Timeshift, Menu Editor, Removable Drives and Media, Advanced
    Network Configuration and About Me. Copies of whole .desktop files under a CaramOS data dir would drift from
    their packages (Exec, Actions). The low-drift way is for caramos-launcher (and the Xfce Control Center) to read a
    small CaramOS table, desktop id to Vietnamese name, for these ids: for example "xfce-display-settings.desktop":
    "Màn hình". It is the C plugin's work: not started. CaramOS Xfce installs in English, so only accounts switched
    to Vietnamese see this.

## Docs

20. DESIGN.md tokens for the new look (colours, radii, sizes from the spec's section 3), and README screenshots once
    the look is announced (1.6.0).
