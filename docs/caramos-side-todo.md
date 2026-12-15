# New default look: what the CaramOS side still has to do

CaramOS Looks has the new look "CaramOS" (presets `caramos`, `caramos-dark`) and the old one as "CaramOS cổ điển"
(`caramos-classic`, `restore: true`), PRs from #91 on. Nothing below is in caramos-looks: each item is a change to
the CaramOS repo (caramos-ota, the ISO build), for after the owner's release decision (spec section 9). Until then
nobody gets the new look unless they pick it in CaramOS Looks.

## Shipping the look

1. **Ship the packs.** The new look needs `themes/caramos-light` and `themes/caramos-dark` (the ChromeOS-theme fork's
   pack, `tools/packs.py` recipe `chromeos_gtk`). caramos-ota must carry them, as it carries the other default packs,
   so the look applies offline on a fresh install.
2. **Sync CaramOS Looks into caramos-ota** (PR #131 holds the synced copy). The ids changed:
   - `caramos` is now the new look and `caramos-classic` the old one. `caramos-restore-look` (Xfce) and its tests call
     `engine.py preset caramos`. To restore the old look they must call `preset caramos-classic`, or `engine.py restore`.
   - The Xfce Control Center's `look()`, the custom-look guard and their tests read `{"preset": "caramos", "restore":
     true}` as "CaramOS's own look". Records written before this change still say that, and `engine.classic()` maps
     them to `caramos-classic`. New records say `caramos-classic`, so these checks must accept both ids.
3. **"Về mặc định CaramOS" restores the classic look** (the `restore` preset) for now. That stays right until the ISO
   default changes (item 4). After that, it should restore whatever the ISO default is.
4. **ISO default.** New installs get the new look: a gschema override (Cinnamon) and caramos-xfce xfconf (Xfce)
   equal to what `engine.py preset caramos` writes, plus a build check that both stay equal (spec section 8,
   item 10).
5. **First login.** `first_run_wanted` returns False when the active record is not a `restore` one. After
   `engine.py adopt` writes the new default as the active look, the chooser must still show once. It offers
   CaramOS, CaramOS cổ điển, Windows and macOS.
6. **Invite only classic users.** The migration that invites old machines to the new look offers it only to accounts
   still on the old CaramOS look (`caramos-classic` or an old `caramos` restore record). It does not offer it to
   accounts that picked Windows, macOS or their own look. Add a notification and a line in the Update Center.
7. **Migration audit.** Every migration that writes panel, theme or applet settings must skip accounts on a
   CaramOS Looks look (the custom-look guard). Re-check them all against the new module ids and against
   `caramos-look-a/b` (Xfce theme layer).

## Control Center (caramos-ota)

8. **Accent "theo chủ đề" for the new theme.**
   - Cinnamon: the applet maps a GTK theme without a colour word to orange. CaramOS Looks' quick copy now returns
     green for `caramos-light/dark`; the applet itself needs the same rule.
   - Xfce: `backends/appearance.accent_for_theme` gets the theme name from `/Net/ThemeName`. On Xfce that name is the
     Looks layer (`caramos-look-a` or `caramos-look-b`), so the accent tile says "Orange · from the theme".
     The Control Center should read the layer's real theme (the layer's `index.theme`, or the Looks active record).
9. **Xfce "Dark mode" tile.** `theme_is_dark` looks for "-dark" in `/Net/ThemeName`. The layer name never has it, so
   the tile says "Disabled" under a dark look. It needs the same fix as item 8.
10. **Xfce quick-settings layout.** The popup (`popup.py`) packs the sliders above the tiles and has no date line.
    The new look (mockups 09, 10) has the tiles first, then the sliders, then the date and the lunar date. A GTK
    stylesheet cannot reorder widgets or add a label, so caramos-ota needs a layout switch: a class or setting that
    CaramOS Looks turns on, as `control-center/quick` does on Cinnamon with its patched copy.
11. **Native Cinnamon applets.** Today the status pill's time, the date pill with the lunar date (`clock` value
    `date-lunar`) and the quick-settings layout live in patched copies that CaramOS Looks makes. They should become
    options of CaramOS's own Control Center and calendar applets, so updates of those applets keep working.
12. **Xfce date pill with the lunar date.** The Xfce clock is the Control Center's. It needs the `date-lunar` format
    ("15/12 7/11 âm") and the lunar block at the bottom of its calendar (mùng 1 and rằm in orange).
13. **Popup gap.** Mockups 05 and 06 leave 8 px between the quick-settings popup and the screen edge. The applet's
    `POPUP_EDGE_MARGIN` is 0.

## Start menus

14. **CaramOS's folder first in the classic menu.** The looks' own menus (launcher, Launchpad, Windows 11 Start) put
    the "CaramOS" group first (`look/menugroups.js`). The classic menu is the system Cinnamenu, which sorts its
    groups by name (`_initAppCategories`), so "CaramOS" comes third in Vietnamese. caramos-ota already patches that
    Cinnamenu (migration `20261203100000_start_menu_search`); a migration and the ISO hook should give the `CaramOS`
    menu id rank 0 in that sort.
15. **Whisker (Xfce).** Whisker 2.8.3 sorts its categories by name in every mode (a `<Layout>` in a merged menu and
    `load-hierarchy` change nothing, tried on a VM), so "CaramOS" stays second after "Accessories". Only a Whisker
    patch or a newer Whisker can put it first.

## Docs

16. DESIGN.md tokens for the new look (colours, radii, sizes from the spec's section 3), and README screenshots once
    the look is announced (1.6.0).
