# Một kiểu giao diện thành màn hình Cinnamon và Xfce như thế nào

Tài liệu này tả đường đi của một kiểu (preset) từ tệp JSON tới màn hình, ở cả hai bản CaramOS. Nó đi cùng ba tài
liệu khác:

- `docs/design-system.md`: các giá trị (token) và các thành phần, kiểu nào giá trị nào, nằm ở tệp nào.
- `docs/acceptance.md`: tiêu chí đo được cho từng thành phần, từng trạng thái.
- `docs/qa.md`: cách kiểm, bằng công cụ trong `tools/qa/`.

Viết ngày 20/12/2026, đối chiếu lại với `main` ở 3176e5f (sau PR #323, vòng soát 3).

## 1. Luật gốc

**Cinnamon là mẫu. Xfce phải giống Cinnamon** (chủ dự án, 20/12: "xfce PHẢI GIỐNG CINNAMON"). Mọi chỗ Xfce khác
Cinnamon là lỗi. Không có "giới hạn được chấp nhận": chỉ chủ dự án duyệt một ngoại lệ, ghi ở `docs/acceptance.md`
(mục "Ngoại lệ đã duyệt", hiện không có). Mục 5 ở cuối tài liệu này là danh sách chỗ còn khác, mỗi chỗ là một việc
phải làm, không phải chỗ được phép khác.

Không ẩn một lựa chọn trên Xfce (`"xfce": false`), không ẩn ô chọn kiểu, không viết lời riêng cho Xfce để che chỗ
thiếu. Xfce chưa làm được thì làm cho Xfce (plugin trong repo CaramOS, gắn từ khoá tính năng như `launcher-4`).
`tests/test_parity.py` giữ danh sách chỗ còn khác (`OPEN_GAPS`) khớp với mã và với mục 5: thêm một chỗ ẩn mới thì
test đỏ; sửa xong một chỗ thì xoá dòng của nó.

Trước khi lấy Cinnamon làm mẫu, soát chính Cinnamon với `docs/design-system.md` (chủ dự án: "cinnamon cũng chưa chắc
đúng").

Khi chính Cinnamon sai một luật của `docs/acceptance.md` (ví dụ ô sáng không cách đều hai bên), sửa ở cả hai bản trong
cùng một PR. Không sửa một bản rồi để bản kia chờ.

## 2. Đường đi của một kiểu

```
look/presets/<id>.json            kiểu chọn nhanh: mỗi phần chọn một module và vài lựa chọn
        |
engine.resolve()                  điền giá trị mặc định của module, chọn giá trị sáng hay tối
        |
        +-- compose()             Cinnamon
        |     module style.css (mẫu) + block.css mỗi vùng của thanh (blocks_zones)
        |     + right_split_css + SOFT_HOVER + status_icons_css
        |     -> stylesheet mà extension caramos-look@caramos nạp; ảnh SVG (build_assets)
        |     apply.py: panel, applet, theme, icon, con trỏ, hình nền (gsettings)
        |
        +-- compose_xfce()        Xfce
              legacy_sel(): thanh "blocks" đổi thành kiểu cũ gần nhất (bar, dock, islands, shelf, unity)
              module xfce.css (mẫu) của kiểu cũ đó + các mảnh XFCE_* trong engine.py
              + right_split_xfce_css + xfce_strip_css + xfce_css_marks (dấu ứng dụng đang mở)
              -> lớp theme GTK 3 "caramos-look-a/b" (xfce.write_layer)
              xfce_layout(): panel và plugin trong xfconf; thuộc tính của xfce4-caramos-plugin
              module "gtk" -> ~/.config/gtk-3.0/gtk.css
```

Các bước chung:

- `engine.resolve()` trả về `sel`: mỗi phần một module (`use`) và đủ mọi lựa chọn.
- Mẫu (`*.css`, `*.svg.in`) dùng cú pháp `@tên@`, `@{ biểu thức }@`, `/*@if ...@*/` (README, "Viết một module").
- Biến của mẫu lấy từ ba chỗ: lựa chọn của module (`derived()`), bảng màu của phần Cửa sổ (`palette` trong
  `look/modules/windows/<id>/module.json`: `TEXT`, `SUBTEXT`, `HOVER`, `SEL`, `FOCUS`, `ACCENT`, `LINE`...),
  và các giá trị engine tính thêm.

### Thanh tác vụ trên Cinnamon

Thanh "blocks" (`look/modules/taskbar/blocks/`) là thanh của mọi kiểu chọn nhanh. Engine tính một lần các giá trị
của thanh trong `blocks_env()` và `blocks_zones()`:

| Giá trị | Nghĩa | Công thức |
|---|---|---|
| `H` | chiều cao phần thanh, không kể "Cách mép màn hình" | `panel_size() - float` (thanh liền: `- 2 * float`) |
| `T` | chiều cao ô của một ứng dụng | `apps_icon + 2 * pad - 9` |
| `TRAY_MARGIN` | khoảng từ ô sáng ở góc phải tới hai mép dài của thanh | `4` khi `tray_radius <= 8`, không thì `max(2, (H - 32) // 2)` |
| `TRAY_R` | bo góc ô sáng ở góc phải | `tray_radius`, "Tròn hẳn" là 999 (CSS lấy tối đa 16) |
| `PLATE_R` | bo góc tấm sau icon ứng dụng | `apps_radius` |
| `BAR_R` | bo góc cả thanh | `min(bar_radius, H // 2)` |
| `INNER`, `OUTER` | lề trong và ngoài của một đảo | `min(4, max(1, pad - 4))`; ngoài: `float` khi đảo tách rời |
| `TRAY_HOVER`, `APPS_HOVER` | màu ô sáng khi trỏ chuột trên khay, trên ứng dụng | `hover_on()`: `HOVER` của theme, trừ khi khối tối trong chế độ sáng hay khối sáng trong chế độ tối |

Ô sáng của ứng dụng là ảnh SVG (`h-h.svg`, `h-f.svg`...): rộng `apps_icon + 8`, cao `T - 6`, ở giữa ô (cách mép trên
và dưới của ô 3 px), nên icon ở giữa tấm và ở giữa thanh; dấu ứng dụng đang mở nằm trong 3 px dưới tấm. Ô sáng của
mọi applet khác là `.applet-box:hover` trong `style.css`.

### Thanh tác vụ trên Xfce

Xfce không vẽ thẳng thanh "blocks". `legacy_sel()` đổi nó thành kiểu thanh cũ gần nhất, và Xfce dùng `xfce.css` của
kiểu đó:

| Kiểu chọn nhanh | Kiểu cũ trên Xfce | Tệp CSS |
|---|---|---|
| CaramOS, CaramOS tối | `shelf` | `look/modules/taskbar/shelf/xfce.css` |
| Windows sáng, tối | `bar` | `look/modules/taskbar/bar/xfce.css` |
| macOS sáng, tối | `dock` + thanh trên `menubar` | `taskbar/dock/xfce.css`, `topbar/menubar/xfce.css` |
| Hyprland sáng, tối; CaramOS cổ điển | `islands` | `look/modules/taskbar/islands/xfce.css` |
| Unity sáng, tối | `unity` + thanh trên `menubar` | `taskbar/unity/xfce.css` (ô của ứng dụng là chính các hình `n.svg`, `h.svg`, `r.svg`, `f.svg`... của Cinnamon; thùng rác ngay sau ứng dụng: `xfce_layout`), `topbar/menubar/xfce.css` |

Đây là gốc của phần lớn chỗ lệch giữa hai bản: cùng một con số (ví dụ khoảng từ ô sáng tới mép thanh) được viết hai
lần, một lần là `TRAY_MARGIN` trong `blocks/style.css`, một lần là `4 + float` trong `bar/xfce.css`. Sửa một chỗ thì
chỗ kia vẫn cũ.

Kiểu cũ chỉ cho hình dạng chung. Số đo thì `compose_xfce` lấy từ chính thanh của Cinnamon (`blocks_env`):

- `cinnamon_bar`: tấm sau icon ứng dụng, nút Start cạnh ứng dụng, đường kẻ của thanh (kiểu CaramOS, Windows), màu
  ô sáng `TRAY_HOVER` và `APPS_HOVER` (`hover_on()`), bo góc `TRAY_R`;
- `start_size()`: cỡ Cinnamon vẽ quả khế (`build_look`): bằng icon của thanh trên khi nằm trên thanh trên, bằng icon
  ứng dụng khi đứng cùng ứng dụng (Windows, Unity), còn lại là "Cỡ" của nút Start. Xfce phóng quả khế tới đúng cỡ đó
  (`START_SIZE`, `start-button/khe/xfce.css`);
- `island_geometry()`: khối tách rời (Hyprland). Panel Xfce cao 48 px, đảo ở hàng 0–42 của nó như đảo Cinnamon ở
  752–794; mọi viên và ô sáng 30 px ở 758–788;
- `xfce_block_islands()` (G6, 21/12): khối tách rời ở dưới hay trên (kiểu cũ `islands` hay "Ba cụm" của `shelf`),
  mỗi vùng một đảo theo khối đầu tiên của vùng, như `blocks_zones()` của Cinnamon: màu, "Độ trong suốt", "Bo góc",
  "Viền" và màu viền riêng của từng khối; vùng không màu thì trong. Mỗi vùng là một panel Xfce, mỗi plugin trong đó
  vẽ một mảnh của đảo (`XFCE_PIECES`): mảnh đầu bo hai góc đầu, mảnh cuối bo hai góc cuối, viền là bóng trong 1 px ở
  cạnh trên, dưới và hai đầu. Nút Start là hộp trong nút của `caramos-launcher` (plugin tô nút ở tầng ứng dụng):
  hộp luôn nằm giữa nút dù margin âm, nên padding làm nó rộng tới mép đảo. Ô sáng trong đảo:
  `xfce_island_patches()` (`TRAY_MARGIN`, `TRAY_R`, `TRAY_HOVER`); icon khay ở giữa đảo nhờ margin của nút, vì
  systray xếp icon theo bề dày panel. Khối tối trên giao diện sáng (hay ngược lại): chữ và icon trong cụm theo `INK`
  của vùng. Thanh ở trên: xfce4-panel cho nút Start hụt 1 px mỗi phía, hộp của nó tràn ra 1 px. Viên ở góc phải lấy màu của khối Khay (`pill_tones` của thanh khối), không
  phải màu chung. Trước đó mọi đảo lấy màu, bo và viền của một khối (`style_from_blocks`: khối Ứng dụng, hay khối
  đầu tiên có màu). Dock: "Viền" của khối Ứng dụng khi chọn khác "Như kiểu này" (`APPS_LINE`, `dock/xfce.css`).

Các tầng CSS trên Xfce, từ thấp lên cao (GTK 3 xét tầng trước, độ cụ thể của selector sau):

| Tầng | Độ ưu tiên GTK | Ai viết |
|---|---|---|
| theme | 200 | lớp `caramos-look-a/b`: theme gốc + CSS của các module (`compose_xfce`) |
| plugin, ứng dụng | 600 | CSS riêng của plugin: ví dụ nút Start `#caramos-launcher-button` (ô tròn 999px), systray; và của chính xfce4-panel: đường kẻ của panel |
| người dùng | 800 | `~/.config/gtk-3.0/gtk.css`: phần `gtk` của module (`xfce_user_gtk`) |

Một luật ở tầng theme không thắng được CSS riêng của plugin, dù selector cụ thể hơn. Muốn đổi thứ plugin tự vẽ thì:

- viết ở tầng người dùng: tệp `gtk.css` của module (khoá `"gtk"` trong `module.json`), như `today/today/gtk.css`
  đặt padding của Hôm nay. **Tệp này chỉ được đọc một lần, lúc xfce4-panel (và plugin) khởi động.** Đổi sáng/tối hay
  đổi một lựa chọn mà panel không khởi động lại thì panel vẫn giữ tệp cũ. Nên trong tệp này chỉ để những gì giống
  nhau ở mọi chế độ. Màu thì đặt tên ở tầng theme (`@define-color caramos_bar_line …` trong `bar/xfce.css`) và tầng
  người dùng chỉ gọi tên (`@caramos_bar_line`): theme đổi theo chế độ thì màu đổi ngay. Cỡ, khoảng cách và bo góc
  thì đặt ở tầng theme, trên phần tử plugin không đặt (ví dụ hộp bên trong nút Start);
- hoặc đổi thuộc tính khác mà plugin không đặt (ví dụ `min-width` cho nút StatusNotifier, vì `sn-button.c` chỉ đặt
  `padding` và `border-width`);
- hoặc thêm một thuộc tính cho plugin (xfconf) và đặc tả nó trong `docs/xfce-plugin-spec-*.md`.

CSS riêng của plugin đã biết:

| Plugin | Đặt gì, ở tầng ứng dụng | Looks làm gì |
|---|---|---|
| systray (`sn-button.c`, xfce4-panel 4.18) | `#sn-button { padding: 0; border-width: 0 }` | `min-width` = icon + 16 |
| `caramos-launcher` (`ln-plugin.c`) | ô tròn 999px, `padding: 4px`, `background-clip: content-box`, màu trỏ chuột riêng | Start cạnh ứng dụng: tầng người dùng bỏ padding và nền của nút (`taskbar/blocks/gtk.css`); tầng theme thắp hộp bên trong nút thành tấm như ứng dụng (`bar/xfce.css`). Start đứng riêng ở đầu kệ: vòng `box-shadow` 4 px quanh ảnh, màu `TRAY_HOVER` (`shelf/xfce.css`). Thanh trên (macOS): `topbar/menubar/gtk.css` và hộp trong nút (X9). Thanh dọc (Unity): như cạnh ứng dụng, hộp trong nút sáng hình ô ứng dụng (`unity/xfce.css`) |
| xfce4-panel 4.18 (`panel-base-window.c`), panel không tự tô nền (`background-style` 0) | `.xfce4-panel.background { border-style: …; border-width: 1px; border-color: shade(<màu nền>, 0.7) }`: đường kẻ 1 px ở cạnh không sát mép màn hình, tối hơn nền 30 % kể cả ở chế độ tối | màu đường kẻ ở tầng người dùng: `#XfcePanelWindow { border-top-color: @caramos_bar_line }` (`taskbar/blocks/gtk.css`); panel tự tô nền (style 1, như panel ở giữa của kiểu Windows) thì không có đường kẻ |
| `caramos-today` (`style.css` của plugin) | `padding: 0 12px 0 8px` | `today/today/gtk.css` ở tầng người dùng |

Các plugin của thanh Xfce trong kiểu Windows (CaramOS Xfce, `xfce4-panel.xml`):

| Id | Plugin | Thành phần |
|---|---|---|
| 1 | `caramos-launcher` (hay Whisker) | nút Start |
| 2 | `docklike` | các ứng dụng |
| 3 | `systray` | khay: Lotus, icon StatusNotifier, icon XEmbed cũ |
| 5 | `caramos-control-center` | nút Control Center (`#caramos-cc-indicator`) và đồng hồ (`#clock-button`) |
| 6 | `caramos-feedback` (plugin có `feedback-1`), không thì `launcher` | Góp ý và hỗ trợ (dấu hỏi): nút rộng bằng icon và CSS, mở menu như applet của Cinnamon; icon cỡ của Cinnamon (`engine.help_icon`, thuộc tính `icon-size`) |
| 15 | `caramos-show-desktop` | góc Hiện màn hình nền |
| 270 | `caramos-today` | Hôm nay |

Kiểu Windows trên Xfce: thanh dưới (panel 1) giữ Hôm nay và góc phải; Start và các ứng dụng nằm trong panel 2, trong
suốt, ở giữa và nổi trên thanh (`xfce.keep_middle_above`), vì xfce4-panel không có vùng giữa.

## 3. Nguồn duy nhất của một token

Một token là một giá trị người dùng nhìn thấy: chiều cao ô sáng, khoảng cách, bo góc, màu, phông. Luật:

1. **Tính một lần, trong engine.** Từ lựa chọn của kiểu. Ví dụ `TRAY_MARGIN`, `PLATE_R`.
2. **Đưa cùng giá trị cho mọi đầu ra.** Mẫu Cinnamon, mẫu Xfce, ảnh SVG. `compose_xfce()` gọi `blocks_env()` của
   thanh tác vụ và đưa cho mẫu Xfce: `APPS_R` (bo của tấm), `START_WITH_APPS`, `TILE_H`, `TILE_W`, `TILE_TOP`,
   `TILE_BOTTOM` (tấm và chỗ của nó), `BAR_H`, `BAR_LINE` (đường kẻ đã trộn trên màu thanh), `TRAY_R`,
   `TRAY_HOVER`, `APPS_HOVER`, `START_MID`, các giá trị của `island_geometry()`, và `START_SIZE` (`start_size()`).
   Dấu ứng dụng đang mở: `MARKS`, `MARK_ACTIVE`, `MARK_OPEN` (ảnh vẽ đúng dấu của Cinnamon), `MARK_ACTIVE_W`,
   `MARK_OPEN_W`, `MARK_H` (`xfce_css_marks()`, X4).
   Riêng Xfce: `APPS_SPACING`, khoảng docklike tự đặt giữa hai nút ứng dụng (bề dày panel chia 10), và `TRASH_W`,
   bề ngang ô vuông của thùng rác. Cả hai đọc từ panel như `xfce.write_panels()` sẽ ghi: Dock không có thanh trên,
   màn hình hẹp thì icon và panel nhỏ đi (`xfce.fitted`), `compose_xfce()` tính trước điều đó (`xfce_fitted`). Còn lại các ô sáng của
   khay: mẫu Xfce còn viết `4 + float` thay cho `TRAY_MARGIN`. Test so CSS của hai bản giữ chúng bằng nhau cho tới
   khi chuyển xong.
3. **Mẫu chỉ được đổi giá trị để hợp với bộ công cụ của nó**, và ghi chú vì sao. Ví dụ: xfce4-panel cấp chỗ cho
   plugin từ mép panel, tính cả đường kẻ 1 px, còn Cinnamon tính từ dưới đường kẻ; nên lề trên ở Xfce là
   `4 + float + 1` khi thanh có đường kẻ ở cạnh đó (`bar/xfce.css`).
4. **Sáng và tối là hai giá trị của cùng một token**, không phải hai luật CSS riêng.
5. **Có test.** Test dựng CSS của cả hai bản và so các giá trị người dùng thấy (lề, padding, bo góc). Sửa một bản mà
   quên bản kia thì test đỏ.

Hôm nay nhiều giá trị của Xfce còn viết tay trong từng `xfce.css` (mục 2). Mỗi lần sửa một thành phần, cho
`compose_xfce()` đưa giá trị của nó vào mẫu Xfce như `TILE_*` và `BAR_*`, hay tính chung trong một hàm của engine
cho cả hai bản như `right_split_css()` và `right_split_xfce_css()`. `docs/design-system.md` ghi token nào đã chung
một nguồn, token nào chưa.

## 4. Thêm hay đổi một token

1. Thêm vào bảng của `docs/design-system.md`: tên, nghĩa, giá trị theo kiểu, chỗ ở Cinnamon, chỗ ở Xfce.
2. Tính trong engine (`blocks_env` hay hàm của module), đưa vào cả `compose()` và `compose_xfce()`.
3. Dùng trong cả hai mẫu.
4. Thêm tiêu chí đo được vào `docs/acceptance.md` nếu người dùng thấy nó.
5. Thêm test cho CSS dựng ra của cả hai bản.
6. Chạy `docs/qa.md` trên hai máy ảo, gắn ảnh cắt vào PR.

## 5. Chỗ Xfce còn khác Cinnamon: việc phải làm

Mỗi chỗ dưới đây là một lỗi chưa sửa, không phải chỗ được phép khác (mục 1). Báo cáo QA ghi nó là FAIL, kèm mã việc
(G1, G2...). `tests/test_parity.py` giữ danh sách `OPEN_GAPS` khớp với mã (lựa chọn tắt trên Xfce, ô chọn kiểu ẩn,
lời riêng cho Xfce) và với các dòng X ở bảng sau: sửa xong một chỗ thì xoá dòng của nó ở cả hai nơi.

Thứ tự: chỗ chủ dự án thấy rõ nhất trước (G2, rồi G6, G4, G7, G8, G9). Mỗi việc một PR; việc cần plugin
mới thì PR plugin ở repo CaramOS, rồi PR Looks gắn lựa chọn vào từ khoá tính năng của plugin.

| Mã | Chỗ khác (soát 20/12) | Việc phải làm |
|---|---|---|
| G2 | Control Center: Xfce có ô chọn bốn kiểu như Cinnamon (CaramOS, nhanh, "Kính kiểu macOS", Windows 11); plugin theo kiểu đang dùng qua `active.json`, `gtk.css` của từng kiểu vẽ nó. "Kính kiểu macOS": plugin 2.20.0 (`cc-tahoe`) xếp bố cục Tahoe, `control-center/tahoe/gtk.css` vẽ kính (X15). Còn khác: chưa so ảnh cắt trên máy ảo Xfce (mới so bản dựng trên Xvfb, không có compositor); ba kiểu kia chưa so bằng ảnh cắt | Chụp cắt bốn kiểu ở hai bản trên máy ảo, còn khác thì sửa |
| G4 | Màn hình khoá: "Đồng hồ đứng yên" (`lock_still`) tắt trên Xfce. Đồng hồ và lời nhắn đã có (21/12, `look/greeter.py`): màn khoá của Xfce là màn đăng nhập (light-locker chuyển sang slick-greeter), nên đồng hồ là đồng hồ của slick-greeter (`show-clock`, `clock-format`) và lời nhắn được in lên một bản sao ảnh nền màn đăng nhập, đúng cột, phông và cỡ chữ của Cinnamon, trên nền tối như hộp đăng nhập, thấp hơn vài px để không dính vào hộp; ghi cho cả máy qua pkexec (`engine.py system greeter`), nên hiện cả ở màn đăng nhập (chủ dự án đồng ý 21/12). Đồng hồ của slick-greeter nằm trên thanh trên cùng, không bao giờ trôi | Chủ dự án quyết "Đồng hồ đứng yên" trên Xfce: đồng hồ ở đó luôn đứng yên, lựa chọn không đổi được gì |
| G6 | Thanh khối: tắt trên Xfce `bar_glass`, `start_glass`, `apps_glass`, `tray_glass`, `start_icon`, `tray_place`, `today_place`, lựa chọn `workspaces_style=big`; `start_place` của `bar`, `dock`, `islands`, `shelf`; `glass` của `dock`, `unity`. Xám khi có thanh liền phía sau các khối hay thanh dọc (`xfce_grey`, 21/12: khối tách rời ở dưới hay trên đã vẽ riêng từng khối, `xfce_block_islands`): `start_transparency`, `start_radius`, `start_border`, `start_border_color`, `apps_border_color`, `tray_transparency`, `tray_radius`, `tray_border`, `tray_border_color`; `bar_border_color` xám ở thanh dọc. Màu, độ trong suốt và viền của khối trên thanh liền (Cinnamon vẽ một đảo trong thanh) Xfce chưa vẽ | Từng lựa chọn: CSS của Xfce (lớp theme, `gtk.css` của module) hay thuộc tính plugin; gỡ `"xfce": false` khi Xfce vẽ như Cinnamon (ảnh cắt hai bản) |
| G7 | Các dòng X còn lại của bảng dưới (X1–X7, X9–X14, X16–X19): trong X5 là Cinnamenu và ô tìm của bảng ứng dụng CaramOS (viên màu, chữ lệch trái 6 px) | Chụp cắt cùng khung ở hai bản cho từng dòng: còn khác thì sửa; không còn khác thì xoá dòng |
| G8 | Lời và lựa chọn riêng của Xfce: tóm tắt riêng của tám kiểu chọn nhanh (`summary_xfce`, nói Xfce thiếu gì), "Bo góc" của thanh trên xám trên Xfce (`xfce_grey`), "Gần đây" và "Phẳng" của menu Cinnamenu ẩn khi Xfce dùng Whisker (`xfce_applies`) | Làm phần Xfce còn thiếu (G2, G6), rồi bỏ `summary_xfce`; hai đảo của thanh trên theo "Bo góc" |
| G9 | Lần chạy QA 20/12 tối (docs/qa.md, mục 6, phân loại từng FAIL). Còn khác thật: đồng hồ CaramOS cổ điển trên Xfce đệm 8 px hai bên (Cinnamon 4–5 px), chữ ngày cách icon màn hình xa hơn; thanh trên Unity đệm 10 px (Cinnamon 8); ô sáng của ứng dụng trên thanh dọc Unity khác màu; lưới icon màn hình nền của Xfce cao hơn 12 px, hàng thưa hơn; CaramOS cổ điển: cả cụm bên phải của Xfce lệch trái 12 px vì dải Hiện màn hình nền 12 px ở mép màn hình (H-1189, H-1192), Cinnamon không có dải đó; Hyprland: icon khay và Góp ý trên Xfce màu chữ đảo của caramos-ota (#534650), Cinnamon đen hơn. Viên ngày "12/11" không phải lỗi: máy ảo Xfce dùng tiếng Anh, plugin chỉ thêm "âm" khi giao diện là tiếng Việt, như Cinnamon | Sửa từng chỗ còn khác. Chạy QA khi hai máy ảo có cùng ứng dụng trong khay |

Bảng dưới: cách Xfce làm thay hôm nay ở những chỗ còn khác. Mỗi dòng thuộc một việc ở bảng trên (`OPEN_GAPS`); chưa
dòng nào là ngoại lệ đã duyệt.

| Mã | Chỗ | Vì sao | Làm thay |
|---|---|---|---|
| X1 | Icon khay kiểu cũ (XEmbed, ví dụ một số ứng dụng Java, Wine) | Là cửa sổ con (socket) của plugin systray: CSS không vào được bên trong, ô sáng và khoảng cách của chúng do plugin quyết | Icon StatusNotifier (Lotus, hầu hết ứng dụng ngày nay) là nút GTK, nhận đủ luật. Icon XEmbed đứng trước các nút đó, cách 8 px |
| X2 | Vùng giữa của thanh | xfce4-panel không có vùng giữa | Kiểu Windows: panel thứ hai trong suốt ở giữa, luôn nổi trên thanh (`keep_middle_above`). Dải liền "Ở giữa": giữa phần trống bên trái khay (`xfce_layout`) |
| X3 | Dải nổi, góc bo của cả thanh | GTK 3 không có `border-image` như St của Cinnamon | Panel vẽ ảnh của dải trải hết bề ngang (`xfce_strips`), plugin ở cửa sổ riêng nhận phần ảnh của chúng (`XFCE_STRIP_UNDER`) |
| X4 | Dấu ứng dụng đang mở | docklike tự vẽ dấu (cairo) ở mép panel, theo cỡ của nó; CSS chỉ đổi màu và phía | Thanh, kệ, Dock: Looks tắt dấu của docklike (`indicator: none`) và vẽ dấu của Cinnamon làm lớp nền thứ nhất của nút (`engine.xfce_css_marks()`): cùng hình, cỡ, màu, cùng chỗ (B26). Lớp nền thứ hai (`none`, `padding-box`) giữ ô sáng cắt bằng viền trong suốt như trước, vì màu nền theo `background-clip` của lớp cuối. Phải ghi `background-size`: không có nó GTK vẽ ảnh SVG lớn hơn nhiều. Unity: nền nút là chính ảnh của Cinnamon (mũi tên vẽ trong ảnh), docklike không vẽ dấu (`indicator: none` trong `module.json` của `unity`). Chưa đổi theo cách này: thanh ở trên cùng màn hình, kệ "3 đảo" và kiểu đảo (Chọn nhanh): ở đó docklike vẫn vẽ dấu của nó (chấm dưới ứng dụng chạy sau, Cinnamon vẽ viên 6 × 3 px). Không kiểu có sẵn nào dùng chúng |
| X5 | Menu Start | Không có Cinnamenu trên Xfce | Bảng ứng dụng C của xfce4-caramos-plugin (`caramos-launcher`): lưới, danh sách; Whisker chỉ cho CaramOS cổ điển. "Start kiểu Windows 11" là menu Windows 11 của chính plugin từ `launcher-5` (2.20.0, `layout=win11`): cùng ghim, cùng cỡ, cùng màu với `winstart.js`. Ô tìm của bảng ứng dụng CaramOS trên Xfce là viên màu `#e7eee9`, chữ lệch trái 6 px; Cinnamon không có viên (`launcher.css` của plugin ở tầng trên gtk.css nên Looks không đè được, cần một thuộc tính mới của plugin) |
| X6 | Chữ đậm trong plugin C | Plugin đặt phông ở tầng dự phòng (`css-fallback`, từ plugin 2.17.0) | Look đặt `font-weight` ở tầng theme; plugin cũ hơn 2.17.0 vẫn giữ chữ đậm của nó |
| X7 | Khoảng cách giữa icon ứng dụng | Cinnamon tính bề ngang nút trong JavaScript (`-caramos-gap`). Docklike đặt khoảng giữa hai nút bằng bề dày panel chia 10 (`gtk_box_set_spacing`), CSS không đổi được | Xfce đổi padding và margin của nút docklike, trừ đi `APPS_SPACING` (`compose_xfce`) trên mọi thanh ngang (`bar`, `shelf`, `dock`): Dock của macOS (panel 84 px, 8 px), kệ CaramOS (56 px, 5 px), thanh Windows (48 px, 4 px; icon 32 px thì panel 56 px, 5 px), ở dưới hay ở trên. Đảo (`islands`) còn tính sẵn 4 px của panel 48 px. Thanh dọc Unity: margin âm của nút (`-3px` ở panel 64 px) bù khoảng đó, mỗi ô cách ô sau 58 px như Cinnamon |
| X9 | Nút Start (mọi thanh) | CSS của plugin `caramos-launcher` ở tầng ứng dụng vẽ ô tròn quanh icon, padding 4 px | `gtk.css` của module (tầng người dùng) tắt ô tròn đó, theme vẽ ô sáng lên hộp trong nút (`#caramos-launcher-button > box`): cạnh ứng dụng (Windows, `taskbar/blocks/gtk.css`), trên thanh trên (macOS, `topbar/menubar/gtk.css`: 34 × 22 px như Cinnamon, đo 20/12). Start đứng riêng ở đầu kệ (CaramOS: vòng 44 px) vẽ bằng `box-shadow` quanh ảnh |
| X10 | Icon mạng, âm lượng của Control Center | Plugin vẽ icon 16 px cố định (`cc-indicator.c`, `cc_icon_new (…, 16, …)`); Cinnamon kiểu CaramOS dùng 18 px | Mỗi icon trong hộp 20 px như Cinnamon (lề 2 px), nên viên cùng bề ngang và cùng chỗ; icon nhỏ hơn 2 px. Sửa thật: plugin trong repo CaramOS |
| X11 | Khoảng giữa các viên của Control Center | Plugin đặt khoảng 8 px của hộp (`gtk_box_new (…, 8)`); GTK 3 không cho CSS đổi khoảng này | Viên thứ hai trở đi `margin-left: -6px`, viên cuối `margin-right: 0`: 4 px như mọi viên khác |
| X12 | Menu và bảng bật lên trong suốt | Cinnamon 6.6 và Xfce 4.18 đều không làm mờ thứ phía sau | Menu Start: kính hình nền đã làm mờ ở cả hai bản (chủ dự án chọn 20/12); Whisker đặc. Bảng bật lên khác chờ chủ dự án (`docs/design-system.md`, mục 4) |
| X13 | Thanh Xfce cao hơn 1 px | xfce4-panel vẽ đường kẻ trên một hàng ngoài chỗ của plugin; Cinnamon vẽ đường kẻ trong thanh | Đường kẻ cùng màu; các ô sáng cùng chỗ (lề trên ở Xfce thêm 1 px). Nhìn: đường kẻ của Xfce cao hơn 1 px |
| X15 | Control Center kiểu macOS ("Kính kiểu macOS", `control-center/tahoe`) | Trên Cinnamon là bản applet sửa riêng (`cc_copy` "tahoe": các khối kính nổi trên màn hình nền, vẽ bằng ảnh SVG của `glass.py`). GTK 3 của plugin vẽ kính bằng CSS | Plugin 2.20.0 (`cc-tahoe`): lớp `.caramos-cc-tahoe`, ô có huy hiệu tròn, mỗi loại thanh trượt một khối có tên, nút tròn ở cuối; `gtk.css` vẽ viên kính bằng dải màu và bóng trong (cùng màu, cùng cỡ với `tahoe.css.in`), bóng ngoài 6 px thay 14 px vì cửa sổ cắt phần ra ngoài mép. Không có compositor: các khối đứng trên thẻ màu của menu macOS. Plugin cũ hơn: thẻ màu như trước. Còn: chưa so ảnh cắt trên máy ảo Xfce |
| X16 | Icon 16 px trong ô của Control Center | Plugin tạo icon ô ở 16 px (`cc_icon_new`) | `-gtk-icon-transform: scale(1.25)` trong `quick/gtk.css`: icon 20 px như Cinnamon, nét hơi mờ hơn |
| X17 | Bảng bật lên cách mép màn hình | Đo 21/12 ở 1920×1080, kiểu Windows: Cinnamon mở lịch cách mép phải 7 px, Xfce 5 px (`cc_look_popup_edge` 4 px + 1 px viền thẻ). CaramOS #298: 6 px khi có giao diện (kiểu cài đặt nhanh giữ 8, CaramOS cổ điển giữ 4) | Đã sửa 21/12; trùng Cinnamon (mép phải x 1912, mép trái 1653) |
| X18 | Chú thích (tooltip) trên thanh | GTK 3 đặt chú thích theo con trỏ khi ô trên thanh cao hơn 48 px (thanh nổi), đè lên mép thanh. Plugin CaramOS (CaramOS #297) vẽ mọi chú thích của thanh như `#Tooltip` của Cinnamon và đặt chúng ngay trên thanh dưới (6 px trên cửa sổ thanh) hay ngay dưới thanh trên; màu và góc lấy từ `#Tooltip` của theme Cinnamon của kiểu (`xfce.tooltip_colours`). Cửa sổ chú thích không có kênh alpha thì góc vuông, nền không trong suốt (xám 40 thay vì 49 trên nền sáng) | Đã sửa 21/12; lệch ≤ 1 px (CaramOS, Windows, macOS) |
| X14 | Nét chữ trên thanh | Thanh Xfce là GTK 3: chữ khử răng cưa theo điểm ảnh con (`/Xft/RGBA rgb`), viền chữ hơi có màu. Cinnamon vẽ chữ trên thanh bằng thang xám | Giữ: đổi `/Xft/RGBA` thì đổi cả mọi ứng dụng |
| X19 | Menu Start kiểu Hyprland ("Khung bảng: Vuông, viền tím", `frame`) | Plugin trước 2.20.0 (không có `launcher-4`): bảng của `caramos-launcher` không có thuộc tính khung, CSS của plugin (`launcher.css`) ở tầng trên gtk.css | Từ `launcher-4` (20/12): `frame = square` và `frame-colors` (7 màu `HY*` của kiểu, `engine.LAUNCHER_FRAME_COLOURS`) vẽ bảng vuông viền 2 px như Cinnamon. Plugin cũ: bảng bo tròn, lựa chọn mờ |

Chỗ chính Cinnamon làm thay (không phải chỗ khác Xfce):

| Mã | Chỗ | Vì sao | Làm thay |
|---|---|---|---|
| C1 | Ô vuông cao hết thanh của applet | `.applet-box` cao bằng thanh | Lề trên dưới (`TRAY_MARGIN`, lề của viên) và bo góc ở `blocks/style.css` |
| C2 | Markup của chữ trên applet (ngày âm của viên ngày) | `set_markup` ngay sau `set_applet_label` đổi chữ thì mất màu và độ nhạt của `<span>` (thấy trên máy ảo 20/12: ngày âm đậm như ngày dương mỗi phút, mùng 1 và rằm không có màu cam) | Đặt cùng markup hai lần (`apply.CAL_APPLET`) |

### Kiểu CaramOS cổ điển: không qua CSS của Looks

`look/presets/caramos-classic.json` có `"restore": true`: chọn kiểu này là trả máy về giao diện CaramOS trước 1.6.0.
Engine ghi `cinnamon.css` rỗng (`run()`, nhánh `restore`), Cinnamon vẽ thanh bằng chính theme Cinnamon-Delight của
caramos-ota; Xfce dùng `xfce.caramos_look()` và CSS đảo của caramos-ota (`panel-islands.css`). Các module của Looks
(`taskbar/blocks`, `islands`) không vẽ gì ở kiểu này, nên sửa ở Looks không đổi được nó.

Vòng soát 2 (20/12) thấy kiểu này khác tài liệu và hai bản khác nhau:

| Chỗ | Cinnamon (theme Cinnamon-Delight) | Xfce (caramos-ota) |
|---|---|---|
| Ô sáng của ứng dụng | `.grouped-window-list-item-box:hover`: tím nhạt `rgba(240, 231, 240, 0.64)` cả nút 48 × 40, tròn hẳn; trên đảo màu kem gần như không thấy (#f5f1e7 thành #f2ebed) | vòng tròn xám 44 × 40 |
| Nút Start | không sáng khi trỏ chuột; đảo của nó sát mép trái màn hình (B6) | sáng vòng tròn 40 px, cách mép 4 px |
| Đồng hồ | chữ cách mép ô sáng 4 px (B4 đòi 8) | 8 px |

Sửa ở repo CaramOS (theme Cinnamon-Delight và CSS đảo Xfce trong caramos-ota), không ở Looks. Chưa sửa: theme này
cũng là theme của mọi cửa sổ trong kiểu CaramOS, nên đổi nó cần chủ dự án đồng ý.

Các plugin C (`xfce4-caramos-plugin`) chỉ tới máy người dùng khi gói mới được dựng và phát hành cùng CaramOS. Sửa
trong plugin thì ghi rõ trong PR: đã dựng gói và cài lên máy ảo chưa.
