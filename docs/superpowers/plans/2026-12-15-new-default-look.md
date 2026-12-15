# New default look (CaramOS) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CaramOS Looks gets the new default look "CaramOS" (ChromeOS layout, CaramOS colours) for Cinnamon and Xfce, and keeps the old one as "CaramOS cổ điển".

**Architecture:** One recoloured window-theme fork becomes the packs `themes/caramos-light|dark`. New modules (`windows/chromeos`, `taskbar/shelf`, `control-center/quick`, `start-menu/launcher`) and new option values (`start-button/khe` picture `khe-circle`, `clock` format `date-lunar`) draw the rest through the existing engine: module CSS for St and GTK 3, patched applet copies for what CSS cannot do (status time, lunar date pill, quick-settings order, launcher). Presets `caramos` / `caramos-dark` are the new look, `caramos-classic` the old one (`restore: true`).

**Tech Stack:** Python 3 (engine, tests with pytest), Cinnamon St CSS + GJS applet patches, GTK 3 CSS (Xfce), SCSS compiled with libsass (fork only).

**Spec:** `docs/superpowers/specs/2026-12-15-new-default-look-design.md` (section 0 wins over the rest).

## Global Constraints

- Tokens: accent `#2b6a44` / `#327a50`; accent-soft `#d6eadc` / `#244331`; orange `#f9a825`; shelf `rgba(238,243,239,0.90)` / `rgba(22,26,23,0.88)`; pill `#d8e3db` / `#2b322d`; surface `#f7f9f7` / `#1e2320`; surface-2 `#e7eee9` / `#2c332e`; track `#dfe7e1` / `#323a34`; titlebar `#eef3ef` / `#262b27`; window `#ffffff` / `#1b1f1c`; sidebar `#f3f6f4` / `#212622`; text `#1a1f1b` / `#e9eee9`; subtext `#5a645d` / `#a6b0a8`.
- Sizes: shelf 48 px; pills 32 px high, radius 16; launcher 624 x 656, radius 24, 8 px from the screen edge and the shelf; quick settings 420 wide, radius 24; tiles 56 high radius 28; sliders 36 high radius 18; menus radius 12.
- Orange only on: the khế, the focused-app mark, lunar mùng 1 / rằm. On tiles are green. Folders stay Tela blue.
- No Google assets, the word "ChromeOS" never in user-visible strings; the app is "CaramOS Looks"; never "máy này" / "this computer".
- No new resident process; no looping animation; no blur.
- Every module selector is scoped by `engine.over_theme()` (already automatic).
- Tests: `make test` through the dev tools' private headless display (`dc-harness/env-run.sh`), never on the desktop's display.
- One PR per phase from fresh main, Vietnamese title/body, merged only with the gated one-liner.

## Review Focus

- A session with no backlight / no battery / no Wi-Fi: quick settings must hide those tiles and pills, not leave holes (Task 5 test: `test_quick_patch_keeps_hidden_rows_hidden`).
- A CaramOS whose CC or calendar applet changed so a patch anchor no longer fits: the look must fall back to the plain applet, not break the bar (Tasks 4–6 tests: `refresh_drops_a_copy_whose_patch_no_longer_fits` extended to the new copies).
- An existing account with `{"preset": "caramos", "restore": true}` in active.json: it must still be "CaramOS cổ điển", never the new look (Task 7 test: `test_old_records_of_caramos_own_look_are_the_classic_one`).
- Dark ↔ light on the new look: `caramos` ↔ `caramos-dark` pair with the user's edits kept (Task 7 test: `test_the_new_look_turns_dark_with_its_pair`).
- Xfce has no centre zone and no St: every new module must still compose for Xfce (existing parametrised `test_every_look_writes_typed_values` + Task 3 test `test_shelf_on_xfce_is_one_bar_or_three_islands`).

---

### Task 1: Window theme fork and packs (PR 1)

**Files:**
- Fork: `VN-Linux-Family/ChromeOS-theme` branch `caramos` (PR into it): `src/_sass/_colors.scss`, `src/_sass/_variables.scss` (window radius 12), regenerated `src/gtk/{3.0,4.0}/gtk*.css`, `src/gtk-2.0/{gtkrc*,assets*}`, new `src/caramos/{recolour.py,cinnamon/,metacity-1/,xfwm4/,CREDITS}`.
- Create: `catalog/chromeos-gtk.json` (fork, pinned commit, recipe `chromeos_gtk`, provides `caramos-light`, `caramos-dark`).
- Modify: `tools/packs.py` (recipe `chromeos_gtk(src_root)`, registered in `RECIPES`).
- Docs: the spec and this plan.

**Interfaces:**
- Produces: pack folders `themes/caramos-light`, `themes/caramos-dark`, each with `gtk-2.0`, `gtk-3.0`, `gtk-4.0`, `cinnamon/cinnamon.css`, `metacity-1`, `xfwm4`, `index.theme`, `COPYING`, `CREDITS`.

- [ ] Fork, recolour with `src/caramos/recolour.py` (libsass compile + hex/rgba maps for the Fluent pieces + PIL recolour of PNGs), scan for Google marks, PR into `caramos`, merge.
- [ ] Recipe copies only; `make packs` builds both; `tests/test_catalog.py` passes (`test_every_caramos_name_in_the_modules_is_built` needs Task 2's module, so the catalog entry lands with a module that names it — add `windows/chromeos` skeleton here).
- [ ] Commit, PR, merge.

### Task 2: `windows/chromeos` module (PR 1 or 2)

**Files:** Create `look/modules/windows/chromeos/{module.json,style.css,xfce.css}`.

**Interfaces:** `set.light.theme = "caramos-light"`, `set.dark.theme = "caramos-dark"`; palette keys as other windows modules (TEXT, SUBTEXT, HOVER, SEL, FOCUS, ACCENT, ONACCENT, MENUBG, MENULINE, MENUSHADOW, LINE) from the tokens; extra vars PILL, SURFACE2, TRACK, ACCENTSOFT, ONACCENTSOFT, ORANGE, SHELF used by later modules. Options as `windows/fluent` (buttons, title, shadow, font, font_size).

- [ ] Test: `test_module_json` and `test_every_option_value_draws` pick it up; add `test_chromeos_palette_is_the_tokens` asserting ACCENT `#2b6a44`/`#327a50` and MENUBG surface.
- [ ] style.css: menus radius 12 and rows 34 high with selection radius 17, tooltips, OSD, notifications, alt-tab on the surface colour.
- [ ] VM check (Cinnamon + Xfce), screenshots, PR, merge.

### Task 3: `taskbar/shelf` and the round khế (PR 3)

**Files:** Create `look/modules/taskbar/shelf/{module.json,style.css,xfce.css,*.svg.in}`; modify `look/modules/start-button/khe/module.json` (choice `khe-circle`), `assets/logo/khe-circle.svg`, `look/engine.py` (`xfce_layout`: panel kind may depend on an option: `"xfce": {"panel": {"by": "style", "islands": "islands", "shelf": "bar"}}`), tests.

**Interfaces:** layout left `start`, center `tasks`, right `tray, printers, notifications, clock, control-center, help`; options `style` (shelf|islands, default shelf), `icon` (24–32, default 32), `align`, `autohide`, `color` (default shelf token), `gap`; no show-desktop item. Indicator: focused = pill plate + 14 x 4 orange mark, running = 4 x 4 subtext dot.

- [ ] Tests: `test_shelf_has_no_show_desktop`, `test_shelf_on_xfce_is_one_bar_or_three_islands`, `test_khe_circle_is_orange_on_a_round_plate` (picture file exists, chosen for both bars).
- [ ] VM check both editions, both styles; PR, merge.

### Task 4: `date-lunar` clock (PR 4)

**Files:** modify `look/modules/clock/clock/module.json` (value `date-lunar`), `look/apply.py` (`cal_copy(on)`: patched calendar copy that adds the lunar label; anchors checked like `cc_copy`; `refresh_copies` remakes it), `look/engine.py` (`build_look`: format `%d/%m` + `look["cal-lunar"] = True`), new `look/cal-lunar.js`, tests.

- [ ] Tests: `test_date_lunar_clock_makes_the_calendar_copy`, `test_refresh_drops_a_copy_whose_patch_no_longer_fits` covers the calendar copy.
- [ ] VM check, PR, merge.

### Task 5: `control-center/quick` (PR 5)

**Files:** create `look/modules/control-center/quick/{module.json,style.css}`, `look/cc-quick/quick.css.in`; modify `look/apply.py` (`cc_copy(kind)` with kind None|"tahoe"|"quick"; quick patch `_caramosQuick()`: tiles first in 2 columns, sliders after, date + lunar footer, time label in the panel button), `look/engine.py` (`look["cc-copy"]`), Xfce CSS for `caramos_xfce_cc` in the module's `xfce.css`; tests.

- [ ] Tests: `test_quick_patch_applies_to_caramos_cc`, `test_quick_patch_keeps_hidden_rows_hidden` (string checks on the patched JS), existing tahoe tests still pass.
- [ ] VM check both editions, PR, merge.

### Task 6: `start-menu/launcher` (PR 6)

**Files:** create `look/launcher.js`, `look/modules/start-menu/launcher/{module.json,style.css}`; modify `look/apply.py` (`LN_KEY = "caramos-launcher"`, `start_copy(..., launcher=False)`), `look/engine.py` (`XFCE_VIEW["launcher"] = 0` icons grid), tests.

**Interfaces:** bubble 624 x 656 at bottom-left above the shelf; search entry; "Mở gần đây" row of 5 (Cinnamon.AppUsage most used); A–Z grid 5 columns in an St.ScrollView; keys: arrows, Enter, Escape, Super; Lotus preedit as launchpad.js; click outside closes.

- [ ] Tests: `test_javascript_parses` covers launcher.js; `test_launcher_switch_in_the_menu_copy`.
- [ ] VM check, PR, merge.

### Task 7: Presets and the first-login chooser (PR 7)

**Files:** `look/presets/caramos.json` (new light), `caramos-dark.json`, `caramos-classic.json` (old, restore); `look/engine.py` (`CLASSIC = "caramos-classic"`, OWN, restore paths load CLASSIC, `with_variant` pair for family `caramos` light = `caramos`), `look/customize.py`, `look/firstrun.py` (4 cards), `assets/previews/*`, `tools/build.py`, schema, tests; `docs/caramos-side-todo.md`.

- [ ] Tests: `test_old_records_of_caramos_own_look_are_the_classic_one`, `test_the_new_look_turns_dark_with_its_pair`, `test_the_chooser_offers_the_new_and_the_classic_look`, existing preset tests.
- [ ] VM check both editions (first-run chooser too), perfbench new vs classic, PR, merge.
