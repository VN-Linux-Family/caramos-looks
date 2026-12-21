# Hệ thống thiết kế của CaramOS Looks

Tài liệu này là hợp đồng về hình của CaramOS Looks: phông nào, cỡ nào, khoảng cách bao nhiêu, ô sáng cao bao nhiêu, bo
góc bao nhiêu, màu nào. Ai sửa CSS của một module, hay thêm một kiểu, đọc ở đây trước. Mỗi giá trị ghi chỗ nó nằm ở
Cinnamon và ở Xfce.

Đi cùng: `docs/system-design.md` (đường đi từ kiểu tới màn hình), `docs/acceptance.md` (tiêu chí đo được),
`docs/qa.md` (cách kiểm). Đối chiếu lại với `main` ở 3176e5f (sau PR #323, vòng soát 3), ngày 20/12/2026.

## 0. Dựa trên gì

**Cách làm.** Hai skill dùng rộng rãi, đã đọc hết từng tệp, chỉnh cho màn hình Linux:

- `design-system-patterns` (wshobson/agents, MIT): token ba tầng (gốc, theo nghĩa, theo thành phần), một nguồn cho mỗi
  giá trị, mỗi bản dựng chỉ là một đầu ra của cùng token. Chọn vì CaramOS Looks dựng một thiết kế ra hai bộ công cụ
  (St của Cinnamon, GTK 3 của Xfce): đúng chuyện skill này giải.
- `design-review` (OneRedOak/claude-code-workflows, MIT): xem trên màn hình thật, đủ mọi trạng thái, mọi lỗi có ảnh,
  xếp loại Chặn, Cao, Vừa, Nhỏ. Chọn vì lỗi chủ dự án thấy là lỗi nhìn bằng mắt (padding một bên), test CSS không bắt
  được.

Repo skill của Anthropic (anthropics/skills) không có skill hệ thống thiết kế hay soát giao diện: `frontend-design` và
`theme-factory` làm trang web và tài liệu, `webapp-testing` kiểm trang web bằng Playwright.

**Giá trị.** Mỗi kiểu lấy chuẩn của hệ điều hành nó giống:

| Kiểu | Chuẩn | Lấy gì |
|---|---|---|
| Windows | Microsoft Fluent 2, Windows 11 | thanh 48 px; bo góc 8 px cho khung (menu, flyout), 4 px cho điều khiển; chữ nét thường 400 và đậm vừa 600, không đậm hẳn; chữ thường từ 12 px |
| macOS | Apple Human Interface Guidelines | thanh menu trên mỏng, chữ 13 pt; Dock bo tròn; ba nút tròn bên trái cửa sổ |
| CaramOS | ChromeOS, Material 3 | kệ 48 dp, vùng trạng thái hình viên thuốc, bo góc lớn |
| Ứng dụng CaramOS Looks | GNOME HIG, libadwaita | khoảng 6, 12, 18, 24 px; nút bo 6 px, thẻ và cửa sổ bo 12 px (theo `DESIGN.md` của CaramOS) |

Chỗ nào kiểu của CaramOS khác chuẩn (ví dụ ô sáng của khay Windows bo 6 px chứ không 4 px), ghi lý do ở dòng của nó.

## 1. Token: ba tầng

1. **Gốc**: con số và màu, không nghĩa. Thang khoảng cách: 1, 2, 4, 6, 8, 12, 16, 24 px. Thang bo góc: 0, 4, 6, 8,
   10, 12, 16, 24 px và "tròn hẳn" (999).
2. **Theo nghĩa**: `bar.height`, `patch.inset`, `patch.radius`, `patch.pad.x`, `text.bar`, `hover`... Tính trong
   engine từ lựa chọn của kiểu.
3. **Theo thành phần**: ô sáng của một icon khay, của đồng hồ, của Hôm nay; tấm sau icon ứng dụng; khung menu Start.

Luật: thành phần chỉ dùng token theo nghĩa, không viết số tay. Hai thành phần cùng loại (mọi ô sáng trên một thanh)
dùng cùng token. Xem `docs/system-design.md`, mục 3.

## 2. Chữ

Một họ phông cho mọi kiểu: **Be Vietnam Pro** (đủ dấu tiếng Việt). Cỡ tính bằng pt; 10 pt = 13,33 px ở 96 dpi.

| Chỗ | Phông | Cỡ | Nét | Cinnamon | Xfce |
|---|---|---|---|---|---|
| Giao diện (menu, ứng dụng) | Be Vietnam Pro | 10 pt | 400 | `org.cinnamon.desktop.interface font-name` | xsettings `/Gtk/FontName` |
| Đồng hồ, chữ trên thanh, thanh trên | theo giao diện | 10 pt | 400 ở mọi kiểu (chủ dự án, 19/12) | `blocks/style.css` `.applet-label` | `#clock-button label` trong `xfce.css` của kiểu cũ |
| Phần trăm pin | theo giao diện | 0,85 em | 400 | `.caramos-cc-panel-battery` | `status/caramos/xfce.css` |
| Hôm nay, dòng ngày | theo giao diện | 9 pt | 400 | `today/today/style.css` | `today/today/xfce.css` |
| Hôm nay, dòng âm lịch | theo giao diện | 8,5 pt, màu phụ | 400 | như trên | như trên |
| Viên ngày (kiểu CaramOS), phần âm lịch | theo giao diện | 10 pt; màu chữ của thanh nhạt 62 %; mùng 1 và rằm #e8930c | 400 | bản sao lịch `apply.CAL_APPLET`: Pango `alpha="62%"`, đặt markup hai lần (giới hạn C2, `docs/system-design.md`) | plugin: `cc_look_date_pill_markup` (alpha 62 %); đồng hồ ở giữa thanh: `.caramos-cc-clock-lunar` `opacity: 0.62` trong `xfce.css` của kiểu cũ |
| Tiêu đề cửa sổ | Windows và CaramOS: Be Vietnam Pro 9.5 ("Thường, nhỏ", chủ dự án 20/12: chữ của kiểu Windows đẹp); macOS: Be Vietnam Pro SemiBold 10; còn lại: theo theme cửa sổ | | | `org.cinnamon.desktop.wm.preferences titlebar-font` | xfwm4 `/general/title_font` |
| Tên ứng dụng trên thanh trên (macOS, Unity) | theo giao diện | 10 pt | đậm (700) khi `bold`, như thanh menu của macOS | `topbar/menubar/style.css` | `topbar/menubar/xfce.css` |

Luật:

- Con trỏ chuột: kiểu CaramOS (sáng và tối) dùng bộ con trỏ của kiểu Windows (`cursor/fluent`), như chủ dự án chọn
  20/12.
- Không trộn nét trên cùng một thanh: mọi chữ trên thanh nét 400. Riêng tên ứng dụng trên thanh trên được đậm, như
  macOS.
- Menu và Control Center: nét 400; tiêu đề một trang được 600 (Fluent: Body Strong). Không đậm hẳn.

## 3. Thanh

`H` là bề dày phần thanh nhìn thấy (không kể "Cách mép màn hình"). Ô sáng của các thứ trên thanh dùng cùng bộ token:

| Token | Nghĩa | Công thức |
|---|---|---|
| `patch.inset` | khoảng từ ô sáng tới hai mép dài của thanh | `TRAY_MARGIN`: 4 khi bo góc ≤ 8, không thì `max(2, (H - 32) // 2)` |
| `patch.height` | cao của ô sáng | `H - 2 * patch.inset` (trừ đường kẻ 1 px nếu thanh có) |
| `patch.radius` | bo góc | `tray_radius`; "tròn hẳn" là nửa chiều cao |
| `patch.pad.x` | khoảng từ nội dung tới mép trái và mép phải của ô sáng | 8 px, hai bên bằng nhau. Icon trạng thái (icon của Control Center, Góp ý) nằm trong hộp rộng hơn icon 1 px mỗi bên, như `.system-status-icon` của Cinnamon: mép icon cách mép ô sáng 9 px, hai icon cạnh nhau cách 18 px. Icon của khay (Lotus, ứng dụng) không có 1 px đó |
| `patch.gap` | khoảng giữa hai ô sáng cạnh nhau | 2 px (1 px mỗi bên) |
| `patch.edge` | khoảng từ ô sáng đầu và cuối thanh tới mép màn hình | thanh dưới 4 px; thanh trên 8 px; có Hiện màn hình nền thì ô cuối đứng ngay trước dải đó |
| `tray.icon` | cỡ icon khay, icon của nút Control Center | `tray_icon` |
| `apps.plate` | tấm sau icon ứng dụng: rộng × cao, bo góc | `(apps_icon + 8) × (T - 6)`, `apps_radius`; `T = apps_icon + 2 * pad - 9`. Tấm ở giữa nút cao `T` (cách mép trên và dưới của nút 3 px), nên icon ở giữa tấm và ở giữa thanh |
| `apps.room` | khoảng trống hai bên tấm, trong nút của một ứng dụng | `(apps_gap - 8) / 2`: nút rộng `apps_icon + apps_gap`, tấm rộng `apps_icon + 8`. Nhóm Start và ứng dụng ở giữa thanh có cùng khoảng trống trước Start, nên nhóm nằm đúng giữa màn hình |
| `apps.pitch` | từ icon ứng dụng này tới icon sau, trên mọi thanh ngang | `apps_icon + apps_gap`: các nút liền nhau trên Cinnamon; Xfce trừ khoảng docklike tự đặt giữa hai nút (`APPS_SPACING`, bề dày panel chia 10) khỏi mỗi nút |
| `apps.mark` | dấu ứng dụng đang mở | ứng dụng đang dùng: viên 16 × 3 px màu dấu; ứng dụng chạy sau: viên 6 × 3 px màu chữ phụ; hoặc chấm 5 px, mũi tên 8 × 4 px ("Dấu ứng dụng đang mở"). Đáy dấu ở đáy ô của ứng dụng, tức trong 3 px dưới tấm (thanh trên: trên tấm) |
| `bar.line` | đường kẻ 1 px của thanh, ở cạnh phía giữa màn hình | `BLINE`: "Viền mảnh" là `LINE` của bảng màu, vẽ trên màu thanh; không có khi thanh không viền |

Vì `patch.pad.x` và `patch.gap` chung, khoảng giữa nội dung của hai thứ cạnh nhau trong khay luôn là 8 + 2 + 8 = 18 px.

**Viên ở góc phải** ("Viên ở góc phải: theo nhóm", kiểu CaramOS). Mỗi thứ ở góc phải là một viên có nền, cả lúc nghỉ:

| Token | Giá trị (thanh 48 px) |
|---|---|
| `pill.height` | 32 px, cách hai mép dài của thanh 8 px (`(H - 32) // 2`) |
| `pill.pad.x` | 10 px hai bên |
| `pill.gap` | 4 px giữa hai viên (lề 2 px mỗi bên) |
| `pill.radius` | tròn hẳn |
| Viên của một icon khay | rộng 36 px, icon 16 px ở giữa (Xfce: icon 20 px của plugin systray thu còn 0,8) |
| Viên mạng và âm lượng | mỗi icon 18 px trong hộp 20 px, hai hộp cách nhau 8 px: 10 + 20 + 8 + 20 + 10 = 68 px |
| Góp ý và hỗ trợ | 40 px: icon 18 px trong hộp 20 px, 10 px hai bên; cách mép phải màn hình 12 px |
| Màu lúc nghỉ, lúc trỏ | `pill_tones()`: nền của viên theo màu khay, tối hơn (sáng hơn ở chế độ tối) khi trỏ |

Ở 1280 px, đo trên hai bản (20/12): viên giờ 1092–1152, mạng và âm lượng 1156–1224, Góp ý 1228–1268.

**Nhóm có chiều cao khác** (được phép theo tiêu chí B1):

- Tấm sau icon ứng dụng (`apps.plate`) thấp hơn ô sáng của khay, để chừa chỗ cho dấu ứng dụng đang mở bên dưới.
- Nút Start đứng cùng các ứng dụng (Windows) thì sáng như một ứng dụng: cùng tấm, cùng chỗ.
- Nút Start đứng riêng ở đầu thanh liền (CaramOS): một vòng tròn 44 px quanh quả khế 36 px, màu `TRAY_HOVER` như mọi
  ô sáng khác (chủ dự án 15/12: không ô vuông).
- Thanh dọc (Unity, có ô): Start và thùng rác sáng đúng hình ô của ứng dụng (54 × 54, bo 11), chỉ không có ô lúc nghỉ.
  Tắt "ô" thì Start sáng 63 × 54 bo 6, thùng rác 63 × 58 bo 14.
- Hôm nay sáng như một thứ trong khay: `patch.*`.

### Giá trị theo kiểu

| Kiểu | Thanh | Bề dày `H` | `patch`: cao, cách mép, bo góc | Icon khay | Icon ứng dụng, tấm | Start |
|---|---|---|---|---|---|---|
| CaramOS, CaramOS tối | dải liền nổi, cách mép 4 px, góc bo 24 | 48 | viên: 32, 8, tròn hẳn (16) | 18 | 32; 40 × 33, bo 12 | khế xoay 36, bên trái; trỏ chuột: vòng 44 px |
| Windows sáng, tối | dải liền sát đáy, đường kẻ trên 1 px | 48 | 39 (40 trừ kẻ), 4, 6 | 16 | 24; 32 × 33, bo 6 | khế kính 24, giữa, cùng ứng dụng |
| Hyprland sáng, tối | ba đảo nổi, cách mép 6 px | 44 (đảo cao 42) | 30, 6 trong đảo, 10 | 18 | không có ứng dụng trên thanh | ẩn (Super mở menu) |
| macOS sáng, tối | Dock dưới, nổi 6 px; thanh trên 26 px | Dock 78, thanh trên 26 | thanh trên: 22, 2, 6 | 16 (thanh trên) | 60, không tấm, dấu chấm; Dock: xem dưới bảng | khế đơn sắc 18, thanh trên |
| Unity sáng, tối | thanh trái 64 px tối ở cả hai; thanh trên 26 px tối | 64, 26 | thanh trên: 22, 2, 6; thanh trái: Start và thùng rác sáng hình ô ứng dụng, 54 × 54, bo 11, cách mép màn hình 5 px | 16 (thanh trên) | 48; ô kính 54 × 54, bo 11, cách nhau 58 px; mũi tên trong ô; thùng rác sau một vạch 37 px | khế đơn sắc 48 (bằng icon ứng dụng), đầu thanh trái |
| CaramOS cổ điển | đảo sát đáy | 48 | 32, 8, tròn hẳn | 18 | 32; tròn hẳn, dấu chấm | khế CaramOS 32, trái |

**Dock** (kiểu macOS). Đo ở `apps_gap` 16 (mặc định), 1280 px:

| Token | Giá trị | Công thức |
|---|---|---|
| `dock.edge` | icon đầu cách mép trái của Dock, thùng rác cách mép phải: 16 px, hai đầu bằng nhau | `8 + apps_gap / 2` |
| `dock.pitch` | từ icon này tới icon sau: 76 px | `apps_icon + apps_gap` |
| `dock.line` | vạch trước thùng rác: cách icon ứng dụng cuối 18 px, cách thùng rác 18 px | `apps_gap / 2 + 10` |

Đo trên Cinnamon (20/12, 9 ứng dụng ghim): Dock từ 242 đến 1039 px, icon đầu ở 258, icon thứ chín ở 866, vạch ở
944, thùng rác ở 963. Xfce: mọi thứ sớm hơn 1 px (Dock rộng 797 px, lẻ, hai bản làm tròn chỗ giữa màn hình khác nhau).

Windows bo 6 px chứ không 4 px như điều khiển của Fluent: `tray_radius` và `apps_radius` của kiểu là 6, và PR #304
đưa Hôm nay về cùng 6 px, để mọi ô sáng của thanh cùng một hình.

**Ba đảo của kiểu Hyprland** (khối tách rời, cách mép màn hình 6 px). Đo ở 1280 × 800 trên hai bản (20/12):

| Đảo | Giá trị |
|---|---|
| Đảo | cao 42 px (752–794), bo 10, màu `start_color`/`tray_color` của kiểu (#eff1f5 sáng, #1e1e2e tối), không viền |
| Trái: không gian làm việc | 6–134; chấm 16 px, cách nhau 8 px, chấm đầu và chấm cuối cách mép đảo 14 px; chấm đang dùng là viên 28 px màu dấu ứng dụng (#7287fd sáng, #b4befe tối), chấm khác chữ của thanh ở 35 %; không gian trống cũng đậm như thế |
| Giữa: đồng hồ | đảo ôm đồng hồ, padding 4 px; trỏ chuột thì sáng một ô 30 px, cách mép đảo 6 px cả bốn phía, bo 10, chữ cách mép ô 8 px |
| Phải: viên | không có đảo, mỗi thứ một viên 30 px (758–788), bo 10 như ô sáng của khay; Góp ý 1222–1262, cách mép màn hình 18 px (6 của đảo, 4 padding của vùng, 8 của applet Góp ý); mạng và âm lượng 1150–1218 |

### Chỗ nằm

| Token | Cinnamon | Xfce |
|---|---|---|
| `patch.*` của khay, Control Center, đồng hồ, Góp ý | `blocks/style.css`: `.applet-box` trong vùng khay (`@TRAY_ZONE@`), `TRAY_MARGIN`, `TRAY_R` | `xfce.css` của kiểu cũ (`bar`, `shelf`, `islands`, `dock`, `unity`, `topbar/menubar`): `#systray-3 button`, `#caramos-cc-indicator > box`, `#clock-button label`, `#launcher-6 button` |
| `patch.*` của Hôm nay | cao: `blocks/style.css` `.applet-box.caramos-today` (`TRAY_MARGIN`); padding: `today/today/style.css` | cao, bo góc: `bar/xfce.css` `#caramos-today-270 button`; padding: `today/today/gtk.css` (tầng người dùng, trên CSS của plugin) |
| Start đứng cùng ứng dụng (`apps.plate`) | `blocks/style.css`, khi `START_WITH_APPS`: `.applet-box.cinnamenu-json-applet` | `bar/xfce.css`: hộp trong nút, `#caramos-launcher-button > box` (`TILE_TOP`, `TILE_BOTTOM`, bo, màu); `taskbar/blocks/gtk.css` (tầng người dùng) bỏ ô tròn của plugin |
| Start đứng riêng (vòng 44 px) | `blocks/style.css`, khi `joined and not START_WITH_APPS`: `.applet-box.cinnamenu-json-applet`, `border-radius: 999px` | `shelf/xfce.css`: `box-shadow` quanh ảnh của nút `#caramos-launcher-1`, màu `TRAY_HOVER` |
| Dock (macOS): `dock.*` | `blocks/style.css`: nút ứng dụng rộng `apps_icon + apps_gap` (`-caramos-gap`), vùng giữa padding 8 px, applet thùng rác không padding (`.applet-box.panel-launchers-cinnamon-org-applet`), vạch `.applet-separator` | `dock/xfce.css`: padding và margin của nút docklike trừ `APPS_SPACING`, padding hai đầu của `#docklike-plugin`; kệ là hộp của docklike kéo dài dưới thùng rác (margin âm bằng `TRASH_W`); hộp của `#launcher-230 button` kéo sang trái tới vạch (margin âm), icon đặt bằng viền trái trong suốt 3 px (X8) |
| Thanh dọc (Unity): ô ứng dụng, Start, vạch, thùng rác | `blocks/style.css` khi `VERT`: ảnh `v-*.svg`, `.applet-box.cinnamenu-json-applet` và `.launcher` (hình ô khi `apps_tile`), `.applet-separator` | `unity/xfce.css`: nút docklike vẽ cùng ảnh (`n.svg`, `h.svg`...), margin âm bù khoảng docklike tự đặt; hộp trong nút Start; vạch ở đáy `#docklike-plugin`; `#launcher-230 button` |
| Viên ở góc phải | `engine.right_split_css()`: `.panelRight .applet-box` (lề `margin` 2 px, padding 10 px, bo theo `tray_radius`), chữ giờ không padding thừa | `engine.right_split_xfce_css()`: lề tính cả "Cách mép màn hình" của kệ; viên của Control Center `margin-left: -6px` từ viên thứ hai, viên cuối `margin-right: 0`; icon `margin: 0 2px`; Góp ý: viền trong suốt 2 px trái, 4 px phải; đảo tách rời: `engine.isles_help()` |
| Ba đảo Hyprland | `blocks/block.css` (mỗi vùng một đảo, `INNER`, `OUTER`); đồng hồ giữa: `blocks/style.css` `.panelCenter .applet-box.calendar-cinnamon-org-applet`; chấm: `blocks/style.css` `.workspace-button` | `engine.island_geometry()` lấy chỗ của đảo Cinnamon cho `islands/xfce.css`: đồng hồ giữa `@MC_BUTTON@` (đảo) và `@MC_BUTTON@ > box` (ô sáng); chấm `#caramos-workspaces > box` (đảo) và `taskbar/blocks/gtk.css` `.caramos-ws` (cách nhau 8 px, tầng người dùng) |
| Đảo của khối tách rời (màu, độ trong suốt, bo góc, viền của từng khối) | `blocks/block.css`, mỗi vùng theo khối đầu tiên của nó (`blocks_zones`) | `engine.xfce_block_islands()`: mỗi plugin của vùng một mảnh (`XFCE_PIECES`: `#caramos-launcher-button > box`, `#caramos-workspaces > box`, `#docklike-plugin`, `#systray-3 > box`, `#caramos-control-center`, `#caramos-feedback-6 button`, đồng hồ giữa); ô sáng `engine.xfce_island_patches()` |
| `patch.*` của thanh trên | `topbar/menubar/style.css` `.panel-top .applet-box`: cao `height - icon - 6` (22 px ở thanh 26 px), bo 6, cách nhau 2 px; ba vùng không lề, không padding (theme CaramOS của kiểu Unity đặt lề 4 px); `.panelLeft` padding 8 px | `topbar/menubar/xfce.css`: cùng các luật của thanh dưới; Control Center và đồng hồ chỉ sáng hộp bên trong, nút không sáng; Start: hộp trong nút `#caramos-launcher-button > box`, ô tròn của plugin tắt ở `topbar/menubar/gtk.css` (tầng người dùng); Góp ý: lề icon 8 px, margin phải 8 px |
| `apps.plate`, `apps.mark` | ảnh `blocks/h-*.svg.in` (`build_assets`): tấm `y="3"`, cao `T - 6` | `bar/xfce.css`, `shelf/xfce.css` `#docklike-plugin button`: nền cắt bằng viền trong suốt, dày `TILE_TOP` và `TILE_BOTTOM` (`compose_xfce` lấy từ `blocks_env`, cộng 3 px như Cinnamon). Dấu: `engine.xfce_css_marks()` vẽ đúng hình, cỡ, màu của dấu trong ảnh Cinnamon thành ảnh riêng; `bar/xfce.css`, `shelf/xfce.css`, `dock/xfce.css` đặt nó làm lớp nền thứ nhất của nút (`.open_group`, `.active_group`, có `background-size`), cách đỉnh nút `TILE_TOP + TILE_H + 3 - MARK_H` (Dock: sát đáy nút, nơi ô của Cinnamon kết thúc); docklike không vẽ dấu của nó (`indicator: none`) |
| `apps.pitch` | `-caramos-gap` (nút rộng `apps_icon + apps_gap`, liền nhau) | `bar/xfce.css`, `shelf/xfce.css`, `dock/xfce.css` `#docklike-plugin button`: padding và margin (âm khi cần) bằng `apps_gap` trừ viền hai bên và `APPS_SPACING` |
| `bar.line` | `blocks/style.css` `border-top: 1px solid @BLINE@` | xfce4-panel tự vẽ đường kẻ, trên một hàng ngoài thanh, ở tầng ứng dụng. Màu: `bar/xfce.css` `@define-color caramos_bar_line` (đường kẻ đã trộn trên màu thanh), `taskbar/blocks/gtk.css` đặt nó cho `#XfcePanelWindow` |
| `patch.edge` | `today/today/style.css` `margin-left`; vùng phải `padding` | `bar/xfce.css` `margin-left` của Hôm nay; `XFCE_EDGES` |
| Bề dày thanh | `panel_size()`, `panels-height` | `panel_size()`, xfconf `/panels/panel-N/size` |

Tấm ứng dụng, nút Start và đường kẻ của thanh trên Xfce đã lấy giá trị từ `blocks_env()` (qua `compose_xfce`). Viên
ở góc phải của kiểu CaramOS tính chung cho hai bản (`right_split_css`, `right_split_xfce_css`). Ô sáng của khay kiểu
Windows còn viết tay trong `bar/xfce.css` (`4 + float`); test giữ chúng bằng Cinnamon. Bảng lệch đo được nằm ở báo
cáo QA của từng PR sửa.

## 4. Màu

Màu lấy từ bảng màu của phần Cửa sổ (`look/modules/windows/<id>/module.json`, `palette`), sáng và tối:

| Theme cửa sổ (kiểu) | Chữ | Chữ phụ | Ô sáng khi trỏ (`HOVER`) | Đang chọn (`SEL`) | Màu nhấn |
|---|---|---|---|---|---|
| `chromeos` (CaramOS, Hyprland), sáng | #1a1f1b | #5a645d | đen 5 % | #d6eadc | #2b6a44 |
| `chromeos`, tối | #e9eee9 | #a6b0a8 | trắng 6 % | #244331 | #327a50 |
| `fluent` (Windows), sáng | #1b1b1b | #5d5d5d | đen 5 % | đen 5 % | #005fb8 |
| `fluent`, tối | #ffffff | #c8c8c8 | trắng 7 % | trắng 7 % | #60cdff |
| `mactahoe` (macOS), sáng | #1d1d1f | đen xám 70 % | đen 8 % | đen 7 % | #0088ff |
| `mactahoe`, tối | #f5f5f7 | trắng xám 62 % | trắng 12 % | trắng 10 % | #0a84ff |
| `caramos` (Unity, cổ điển), sáng | #2d2d2d | #6b6b6b | đen 6 % | đen 6 % | #e8772e |
| `caramos`, tối | #f2f2f2 | #b5b5b5 | trắng 8 % | trắng 8 % | #f08a3c |

Trạng thái của ô sáng trên thanh:

| Trạng thái | Màu | Hình |
|---|---|---|
| Nghỉ | không nền (trừ viên của kiểu có viên) | |
| Trỏ chuột | `HOVER` của theme; trên thanh: `TRAY_HOVER` (khay, Start, đồng hồ), `APPS_HOVER` (ứng dụng, thùng rác) | `patch.*` |
| Bấm, đang mở | như lúc trỏ chuột (Cinnamon `:checked`, Xfce `:checked`, `:active`) | như lúc trỏ chuột |
| Ứng dụng đang có cửa sổ trước | tấm màu `FOCUS` của kiểu (`apps_active_color`) | `apps.plate` |

`TRAY_HOVER`, `APPS_HOVER` (`engine.hover_on`): `HOVER` của theme, trừ khi khối tối mà chế độ sáng hay khối sáng mà
chế độ tối; khi đó đen 6 % trên khối sáng, trắng 8 % trên khối tối. Thanh Unity tối ở cả hai chế độ: trước 20/12 Cinnamon
sáng Start và thùng rác bằng đen 6 % trên thanh tối, không nhìn thấy. Xfce lấy cùng giá trị (`compose_xfce`).

Độ trong suốt của thanh: `transparency` của kiểu (Windows 6 %). Chữ và icon trên thanh trong suốt phải đọc được trên
hình nền sáng và tối (tiêu chí B11).

**Quy tắc: không thứ gì đang sống phía sau một menu được hiện qua menu.** Cửa sổ, icon và chữ trên màn hình nền
không bao giờ nhìn thấy qua nền của menu. Cinnamon 6.6 và Xfce 4.18 không làm mờ được thứ phía sau; ở nền 94 % ngôi
sao của App Center phía sau còn rõ, ở 97 % còn nhận ra (đo trên ảnh 20/12). Vẻ kính, nếu có, chỉ là hình nền.

**Menu Start: kính hình nền (chủ dự án chọn 20/12).** Nền của bảng ứng dụng CaramOS (`start-menu/launcher`) là mảnh
hình nền nằm ngay dưới bảng, làm mờ vừa, màu của bảng phủ lên trên. "Độ trong suốt" là phần hình nền hiện qua màu:
0 % thì đặc, 30 % (mặc định của kiểu CaramOS) thì màu 70 % trên kính. Độ mờ: 8 px ở ảnh cao 720 (chủ dự án chọn
"Mờ vừa", 20/12): núi, cây, mặt nước của hình nền vẫn nhận ra qua bảng. Mờ 36 px như Launchpad thì bảng trông như đặc
(ảnh so sánh 20/12). Ảnh mờ, theo thứ tự tìm:

1. bản Tùy biến làm (`engine.menu_glass`, `wallimg.glass`) khi áp kiểu, và khi "Việt Nam mỗi ngày" đổi ảnh
   (`engine.daily_photo`): `glass-<16 số hex đầu của SHA-256 đường dẫn ảnh>.jpg` trong
   `~/.config/caramos/look/build/wall`, cao 720, mờ 8 px, giữ màu của ảnh; chỉ dùng khi không cũ hơn ảnh;
2. không có bản đó (ví dụ ảnh đặt bằng phần mềm khác sau khi áp kiểu): bản mờ 36 px của Launchpad, `blur/<tên>` của
   bộ `caramos-wallpapers` hay `<tên>-blur.jpg` cạnh ảnh. Vẫn là kính, chỉ mờ hơn.

Không có ảnh mờ nào thì bảng đặc. Kính đặt ảnh như "Phóng to": phủ kín màn hình, giữa màn hình, dịch theo chỗ của
bảng.

| | Cinnamon | Xfce |
|---|---|---|
| Kính | `launcher.js`: `glassPicture()`, lớp `.caramos-ln-glass` dưới bong bóng, `_glassStyle()` | `caramos-launcher` của xfce4-caramos-plugin: `ln_pad_glass_path()`, `ln_window_glass_css()` (nền nhiều lớp của thẻ) |
| Màu trên kính | `.caramos-ln`: `rgba(LNBG_HEX, (100 - transparency) / 100)`; Hyprland: `HYBG` | `opacity` = 100 − "Độ trong suốt"; tông `#f7f9f7`, tối `#1e2320` |
| Menu Start của kiểu khác | Windows, CaramOS cổ điển: đặc (`MENUBG`); Launchpad (macOS, Unity): hình nền mờ phủ cả màn hình | Windows: `caramos-launcher`, `opacity` 100 nên đặc; Launchpad: như Cinnamon; cổ điển: Whisker |
| Whisker (plugin chưa có launcher) | | đặc (`LNBG_HEX`): CSS không biết Whisker mở ở đâu nên không đặt được kính |

Giới hạn: kính coi hình nền đặt kiểu "Phóng to". Đặt kiểu khác ("Vừa khít", "Ở giữa", "Kéo giãn", "Lát") thì mảnh
mờ không khớp chỗ với hình nền, nhưng vẫn chỉ là hình nền.

**Bảng bật lên khác: còn mở.** Những nền sau còn trong suốt trên thứ phía sau, chờ chủ dự án quyết có làm kính như
menu Start không:

- Control Center kiểu nhanh (`QSURFACE`, 94 %);
- menu và bảng bật lên của kiểu CaramOS (`MENUBG` của `windows/chromeos`, 94 %): menu chuột phải, lịch, menu applet;
- Control Center kiểu Windows (`CCBG`, 99 %);
- menu và bảng bật lên của kiểu Unity (Cinnamon-Delight, 93 %, tối 94 %): menu chuột phải, lịch, Control Center;
  trên Xfce thẻ Control Center của kiểu này (`control-center/caramos/gtk.css`) lấy đúng màu đó.

Trước khi có quyết định, M7 (`docs/acceptance.md`) ghi những bảng này vào báo cáo của kiểu CaramOS.

## 5. Thành phần

Mỗi dòng: thành phần, Cinnamon vẽ bằng gì, Xfce vẽ bằng gì, token nó dùng.

| Thành phần | Cinnamon | Xfce | Token |
|---|---|---|---|
| Thanh dưới | panel Cinnamon + `blocks/style.css`, `block.css` | xfce4-panel, panel 1 (+ panel 2 cho phần giữa) | `bar.*` |
| Thanh trên | panel trên + `topbar/menubar/style.css` | panel trên + `topbar/menubar/xfce.css` | `bar.*` thanh trên |
| Nút Start | applet `caramos-khe`, Cinnamenu hay menu Windows 11 | `caramos-launcher` (plugin 2.20.0) | `apps.plate` cạnh ứng dụng (Windows); vòng 44 px khi đứng riêng (CaramOS); hình ô ứng dụng trên thanh dọc (Unity); quả khế cỡ `start_size()` |
| Ứng dụng | `grouped-window-list` + ảnh SVG | `docklike`, dấu ứng dụng đang mở là ảnh của `xfce_css_marks()`; Unity: cùng ảnh SVG làm nền nút | `apps.*` |
| Hôm nay | applet `caramos-today` | plugin `caramos-today` (270) | `patch.*`, chữ mục 2 |
| Icon khay (Lotus, ứng dụng) | `systray`, mỗi icon một `.applet-box` | `systray` (3), mỗi icon một nút | `patch.*`, `tray.icon` |
| Icon khay kiểu cũ (XEmbed) | như trên | cửa sổ con, không nhận CSS | chỗ còn khác (X1, việc G7), `docs/system-design.md` mục 5 |
| Nút Control Center | applet `caramos-control-center` | `caramos-control-center` (5), `#caramos-cc-indicator` | Windows: `patch.*`, icon 16 px trong hộp 18 px, hai hộp cách nhau 16 px (mép hai icon cách 18 px). CaramOS: viên giờ và viên mạng/âm lượng (mục 3, Viên ở góc phải) |
| Đồng hồ | applet đồng hồ | `#clock-button` trong plugin 5 | `patch.*`, chữ 10 pt |
| Thông báo | applet thông báo | plugin thông báo | `patch.*` |
| Góp ý và hỗ trợ | applet `caramos-help@caramos`, icon dấu hỏi, menu | `caramos-feedback` (6, plugin có `feedback-1`; plugin cũ: `launcher`), menu như applet; CSS của Looks viết cho `#launcher-6` đổi thành `#caramos-feedback-6` (`engine.compose_xfce`); CaramOS cổ điển: `panel-islands.css` của caramos-ota | `patch.*`; icon cỡ symbolic của vùng giữ nó trên Cinnamon (`engine.help_icon`): 18 px ở kệ CaramOS và Hyprland, 16 px ở thanh Windows, thanh trên, CaramOS cổ điển |
| Hiện màn hình nền | applet `cornerbar@cinnamon.org` sát mép phải + `blocks/style.css` (`.applet-cornerbar-box`) | `caramos-show-desktop` (15), `bar/xfce.css` | dải 8 px cao hết thanh; trỏ vào thì sáng màu `TRAY_HOVER`, vạch 1 px `LINE` ở mép trái cao hết dải |
| Menu Start | Cinnamenu (`start-menu/launcher`, `win11`, `launchpad`, `cinnamenu`) | bảng của `caramos-launcher` (thuộc tính `LAUNCHER_PROPS` trong `xfce.py`); Whisker cho cổ điển | khung: Windows bo 8, CaramOS bo 24, macOS bo 16; nền: kính hình nền (mục 4) hay đặc |
| Control Center, trang thứ hai | applet + `control-center/<id>/style.css` | plugin 5 + `gtk.css` của module | Windows: khung bo 8, ô bo 6, cao 46 |
| Lịch (bấm đồng hồ) | applet lịch (bản sao `apply.CAL_APPLET`) + `clock/clock/style.css`; bo góc: `control-center/<id>/style.css` | trang lịch trong thẻ Control Center (plugin 5, bề ngang từ `style.css` của plugin) + `clock/clock/gtk.css` | rộng 260 px; ô ngày 28 × 37 tròn, cách 2 px (cột 32, hàng 41); thứ trong tuần 24 px dưới hàng tháng, tuần đầu 35 px dưới thứ; ngày thường màu phụ, cuối tuần màu chữ đậm, tháng khác 32 %; hôm nay màu nhấn; ngày âm, mùng 1 và rằm màu cam; "Cài đặt Ngày và Giờ" không vạch, 51 px dưới tuần cuối, cao 38, chữ cách mép 19, khi trỏ như dòng menu (`SOFT_HOVER`: 10 px, `GLOW`); bo góc như khung Control Center của kiểu (CaramOS, Hyprland 24; Windows 8), ở macOS và Unity như khung menu của kiểu (12; Xfce: thẻ Control Center màu và bo như khung đó, `control-center/tahoe`, `control-center/caramos`); mọi kiểu dùng khoảng cách của theme gốc caramos-light (`.calendar` 6 × 12, hộp tháng cách 6, ô ngày 28 × 28, thứ trong tuần 1em, nhãn tháng 2 px, đầu lịch cách 6) |
| Thông báo hiện lên | `notifications` của Cinnamon | xfce4-notifyd | góc theo kiểu |
| Thanh tiêu đề cửa sổ | theme Muffin của theme cửa sổ | theme xfwm4 của theme cửa sổ | chữ mục 2 |
| Chữ trên màn hình nền | Nemo desktop | xfdesktop | chữ trắng có bóng |
| Trình quản lý tệp | Nemo + `files/<id>` | Nemo cũng là trình mở thư mục mặc định (`xdg-mime query default inode/directory`: `nemo.desktop`; ghim "Tệp" của docklike là `nemo`), cùng `files/<id>/gtk.css`; Nemo không có thanh menu và bảng bên là "Địa điểm", như Cinnamon, ở mọi kiểu (`apply.NEMO_LOOK`, #321), kiểu CaramOS gốc trả lại; Thunar có sẵn trên Xfce chỉ nhận cách xem và cỡ icon (`xfce.FILES_THUNAR`) | theo theme cửa sổ |

## 6. Ứng dụng CaramOS Looks

Theo `DESIGN.md` của CaramOS: libadwaita, Be Vietnam Pro 10 pt, lề 24 px, danh sách bo 12 px, không nền chuyển màu,
không thẻ trang trí. Thêm:

- Không hiện một giá trị người dùng không biết là gì. Lựa chọn giữ cài đặt sẵn có của máy tên là "Mặc định của máy"
  (chủ dự án 20/12: "Như trong cài đặt" không ai hiểu). Khi biết giá trị thật thì ghi ngay trong ô chọn, trước chữ đó:
  "Be Vietnam Pro (mặc định của máy)", "Cỡ 10 (mặc định của máy)".
- Ô xem trước của một kiểu là ảnh chụp thật của kiểu đó, cùng độ phân giải ở hai bản. Trang chọn giao diện ở lần
  đăng nhập đầu (`firstrun.py`): ảnh chụp ở 1920 × 1080, mở menu Start (macOS: mở Control Center), đủ sáng và tối;
  các thẻ xếp lưới 3 cột; thẻ đang chọn vẽ như ô ảnh của trang Kiểu (`.thumb-frame`), không tô nền (chủ dự án 21/12).
- Câu chữ: tiếng Việt viết trước, tiếng Anh viết riêng (xem mục 7).

## 7. Câu chữ: tiếng Việt viết trước, tiếng Anh viết riêng

Chủ dự án 21/12: hai ngôn ngữ chạy song song, không dịch từ tiếng Anh sang tiếng Việt.

- Viết câu tiếng Việt trước, như người Việt vẫn nói với nhau. Không nghĩ bằng tiếng Anh rồi dịch ra.
- Câu tiếng Anh (`look/en.json`) viết riêng cho người đọc tiếng Anh, theo ý, không dịch từng chữ của câu tiếng Việt.
- Đọc to câu tiếng Việt trước khi gửi: nghe như dịch thì viết lại.
- Câu đã bị gạch và câu thay (21/12):
  - "Bạn quen dùng máy nào?" → "Chọn giao diện quen thuộc"
  - "Chọn một kiểu, máy đổi ngay." → "Bấm vào một giao diện để dùng ngay."
  - "Lúc nào cũng đổi lại được trong CaramOS Looks." → "Bạn có thể tùy chỉnh lại sau trong CaramOS Looks."
- Chữ người dùng thấy không dùng từ dịch thẳng từ tiếng Anh: "kệ" (shelf), "đảo" (island), "máy đổi" (the computer
  changes). Gọi là "giao diện", "thanh tác vụ", "thanh nổi". Tài liệu và mã cho người làm thì vẫn dùng các từ đó.
