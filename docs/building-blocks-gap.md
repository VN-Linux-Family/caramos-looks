# CaramOS Looks còn thiếu gì: chỉnh từng phần, đến từng chi tiết

Ngày 16/12 chủ dự án gửi hai ảnh một màn hình Hyprland và dặn: "mình không làm màu, mình thêm những thứ chưa có trong
customize, mình thiếu gì thì thêm vào". Chủ dự án muốn chỉnh được sâu, từng phần một. Ví dụ: chuyển các đảo lên trên
thì thanh trên cũng phải là đảo được. Hôm nay chưa làm được.

Tài liệu này không làm một kiểu chọn nhanh giống ảnh. Nó làm ba việc:
- đi qua từng thứ thấy trong ảnh;
- đi qua mọi module của CaramOS Looks;
- đi qua mọi chỗ cùng một ý mà mỗi module làm một kiểu.

Mỗi dòng ghi:
- hôm nay làm được gì;
- còn thiếu gì;
- lựa chọn đề xuất: khoá trong `module.json`, các giá trị, giá trị mặc định;
- Xfce làm được không, và bằng cách nào.

Đối chiếu với:
- `main` của caramos-looks ở aa69075 (16/12);
- `main` của CaramOS ở 1d065c1;
- máy ảo CaramOS 1.5.4 Cinnamon (Cinnamon 6.6.4).

## Quy tắc chung

- **Giá trị mặc định giữ nguyên mọi kiểu chọn nhanh hôm nay, từng điểm ảnh.**
  - Trên Cinnamon: CSS, bố cục và thiết lập của mọi preset giống hệt, từng byte.
  - Trên Xfce: preset được đổi để giống Cinnamon hơn, khi một phần trước kia tắt nay làm được (chủ dự án, 16/12). Lý
    do: CaramOS Looks ra mắt cùng CaramOS 1.6.0, nên chưa máy Xfce nào dùng các preset này. Riêng CaramOS cổ điển giữ
    y nguyên trên cả hai bản. Mỗi PR như vậy ghi rõ preset nào đổi, kèm ảnh trước và sau.
  - Không lựa chọn mới nào có trong preset.
  - `make test` có thêm một test: mọi preset dựng ra đúng CSS, bố cục panel và thiết lập như trước. So với bản chụp
    lấy từ aa69075.
- **Tên khoá dùng chung.** Cùng một ý thì cùng một khoá, ở mọi module (phần 2). Khoá cũ giữ nguyên, để tệp
  `.caramos-look` cũ còn đọc được. Ví dụ: giữ `transparency` (độ trong suốt) chứ không đổi thành độ đục.
- **Nâng cao.** Lựa chọn ít dùng nằm ở "Nâng cao" (`"advanced": true`), như "Tự ẩn" hôm nay.
- **Xfce.** Phần nào Xfce không làm được thì đánh dấu `"xfce": false`: trên Xfce lựa chọn đó không hiện và giữ mặc định.
- **Plugin C của Xfce.** Việc cần sửa xfce4-caramos-plugin (Control Center C, bảng ứng dụng C của CaramOS PR #199) thì
  không sửa trong repo này. Mỗi việc như vậy có một bản đặc tả `docs/xfce-plugin-spec-*.md`, gửi cho điều phối.
- **Mỗi khối là một PR nhỏ.** Làm Cinnamon trước, Xfce khi làm được.
- **Lời tiếng Việt.** Viết tiếng Việt trước, kiểu nói thường. Không viết "máy này".

Ký hiệu cột Xfce:
- **CSS**: lớp CSS theme của CaramOS Looks làm được;
- **XML**: `xfce4-panel` (xfconf) hoặc plugin có sẵn của Xfce làm được;
- **C**: cần plugin C, có đặc tả;
- **Không**: Xfce không có cách;
- **Thử**: chắc làm được, nhưng phải thử trên máy ảo trước khi hứa.

---

## 1. Ảnh có gì, và khối nào lo

| # | Thấy trong ảnh | Khối lo việc này |
|---|---|---|
| 1 | Thanh dưới không liền: mấy cụm nổi tách nhau, cách mép màn hình vài điểm ảnh | 2 (kiểu đảo, `float`), 3 |
| 2 | Cụm trái: 6 chấm không gian làm việc, chấm đang dùng dài và sáng hơn | 3.3 |
| 3 | Cụm giữa: chỉ có đồng hồ "Sat 16 21:28" | 3.1, 5 |
| 4 | Bên phải tách bốn viên: (âm lượng, Bluetooth, mạng, VPN), (pin 80%), (bàn phím), (thông báo) | 3.2, 4 |
| 5 | Pin hiện số phần trăm | 4.2 |
| 6 | Viên "11 new notifications (11 total)" nổi trên thanh, góc phải | 4.4 |
| 7 | Bảng mở ứng dụng ở giữa: ô tìm có viền, danh sách chữ hai cột, không biểu tượng, mục chọn có viền | 7 |
| 8 | Mọi chữ một phông monospace: thanh, bảng ứng dụng, cửa sổ | 9.2 |
| 9 | Cửa sổ vuông góc, viền mảnh một màu, không thanh tiêu đề | 9.1 |
| 10 | Thanh tối, hơi trong, chữ và biểu tượng sáng | 2 |
| 11 | Màn hình nền không có biểu tượng | 10 |
| 12 | Hình nền mờ | 10 |

---

## 2. Một bộ lựa chọn chung cho mọi thanh (làm trước)

Đây là khối mở đường cho mọi khối sau: đảo lên trên, màu thanh, thanh trên kiểu đảo.

### 2.1 Hôm nay mỗi thanh một kiểu

| Lựa chọn | `bar` (Windows) | `dock` (macOS) | `unity` | `shelf` (CaramOS) | `islands` (cổ điển) | `topbar/menubar` |
|---|---|---|---|---|---|---|
| Vị trí | dưới, trên | chỉ dưới | chỉ trái | chỉ dưới | chỉ dưới | chỉ trên |
| Kiểu (liền / đảo / nổi) | liền, nổi bằng `float` | một khối giữa | liền dọc | `style`: liền, 3 đảo | 3 đảo | liền |
| Màu nền | `color` | `color` | `color` | `color` | không có (theme vẽ) | `color` |
| Độ trong | `transparency` 0–60, mặc định 6 | 0–90, 64 sáng / 52 tối | 0–60, 18 | không có (cố định 18 % sáng, 22 % tối) | không có | 0–100, 100 |
| Màu chữ, biểu tượng | tự tính | theo theme | theo theme | tự tính | theo theme | `fg` |
| Bo góc | `radius` 0–24, 0 | `radius` 0–32, 24 | không | không (viên 16 px cố định) | không (theme) | không |
| Cách mép màn hình | `float` 0–16, 0 | cố định | không | không | không | không |
| Chiều cao | `height` 36–64, 48 | theo `icon` + 24 | theo `icon` + 16 | theo `icon` + 16 | theo `icon` + 16 | `height` 22–36, 26 |
| Cỡ biểu tượng | `icon` 16–32 | `icon` 40–80 | `icon` 32–64 | `icon` 24–32 | `icon` 24–40 | không |
| Khoảng cách biểu tượng | `gap` 4–32 | `gap` 4–32 | `gap` 6–32 | `gap` 8–32 | không | không |
| Dấu ứng dụng đang mở | `indicator` pill, dot, none | dot, none | arrow, none | cố định (vạch cam, chấm) | không | |
| Viền | không | không | không | cố định 1 px ở viên phải | theme | không |
| Kính mờ | `glass` | `glass` | `glass` | không | không | không |
| Tự ẩn | `autohide` | `autohide` | `autohide` | `autohide` | `autohide` | không |

Chọn màu hôm nay có:
- ô "Màu của kiểu", đổi theo sáng/tối;
- năm màu;
- "Màu khác…".

Màu khác bị bỏ khi đổi sáng/tối (`engine.with_variant`), thanh quay về màu của kiểu. Như vậy "tự động theo sáng/tối"
đã có nhưng không nói thành lời, và không có cách giữ một màu riêng cho cả hai.

### 2.2 Bộ lựa chọn chung đề xuất

Mọi thanh (`bar`, `dock`, `unity`, `shelf`, `islands`, và thanh trên `menubar`) có đủ các khoá dưới đây, trừ khi thật sự
không làm được (ghi ở cột "Không có ở"). Giá trị mặc định của từng module là giá trị nó vẽ hôm nay.

| Khoá | Kiểu | Giá trị | Mặc định | Không có ở | Xfce |
|---|---|---|---|---|---|
| `position` | choice | `bottom`, `top`, `left`, `right` | vị trí hôm nay | `islands`, `shelf`: không có `left`/`right` (đảo nằm ngang); `menubar`: chỉ `top` | XML (mã vị trí `p=` của xfce4-panel; đảo trên dùng ba mã góc trên: Thử) |
| `style` | choice | `strip`: liền một dải; `islands`: ba đảo (trái, giữa, phải); `floating`: một dải nổi, bo góc, cách mép | `bar`: `strip`; `shelf`: giữ khoá `style` cũ (`shelf` = `strip`); `islands`: `islands`; `menubar`: `strip`; `dock`: `floating` | `unity` (dọc) | XML + CSS: đảo là ba panel, như CaramOS cổ điển |
| `color` | color | "Tự động (theo sáng/tối)" thay chữ "Màu của kiểu", năm màu, Màu khác | màu hôm nay; `islands`: `theme` (không ghi CSS) | | CSS (bar, shelf, islands qua `@define-color caramos_island`), XML (`dock`, `unity`, `menubar`: xfce4-panel tô) |
| `color_both` | switch | Màu khác giữ nguyên cho cả sáng và tối | tắt | | như `color` |
| `transparency` | int 0–90 % | | giá trị hôm nay; `shelf`: 18 sáng / 22 tối; `islands`: `theme` | | CSS/XML; cần compositor của xfwm4 (bật sẵn). Không có compositor: nền đục |
| `fg` | color | Tự động (đủ tương phản với nền), Sáng, Tối, Màu khác | Tự động; `menubar` giữ mặc định hôm nay | | CSS. Chỉ đổi chữ và biểu tượng symbolic; biểu tượng màu của khay giữ nguyên |
| `radius` | int 0–32 px | bo góc của dải hoặc của mỗi đảo | `bar` 0, `dock` 24, `shelf` 0 (dải) / theo chiều cao (đảo), `islands` theo theme, `unity` 0, `menubar` 0 | | CSS |
| `float` | int 0–16 px | cách mép màn hình | 0; `dock` giữ khoảng hôm nay | | CSS khi `style` = `islands` (mỗi đảo là panel riêng). Dải liền: ảnh nền panel (mục 12, 16/12) |
| `height` | int 24–64 px | chiều cao dải hoặc đảo | công thức hôm nay (`icon + 16`...) | | XML (`size`) |
| `icon` | int | cỡ biểu tượng ứng dụng | hôm nay | `menubar` | XML |
| `gap` | int 0–32 px | khoảng cách giữa biểu tượng ứng dụng | hôm nay; `islands` 16 (mới) | `menubar` | CSS |
| `indicator` | choice | `pill`: tấm nền; `dot`: chấm dưới; `line`: vạch dưới; `arrow`: mũi tên cạnh (Unity); `none` | hôm nay; `shelf`: `line` (vạch cam như hôm nay); `islands`: theo theme | `arrow` chỉ ở `unity`; `pill` không ở `dock` | CSS + thiết lập của docklike (`indicatorStyle`) |
| `active_color` | color | Tự động, màu nhấn của hệ thống, năm màu, Màu khác | Tự động | `menubar` | CSS (`button.active_group`) |
| `mark_color` | color | Tự động, cam CaramOS, màu nhấn, Màu khác | Tự động | `menubar` | XML (`indicatorColor` của docklike, shelf đã ghi) |
| `border` | choice | `none`, `hairline` (1 px, 8 % màu chữ), `accent` (1 px màu nhấn), `custom` | `none`; `shelf` giữ viền 1 px hôm nay ở viên phải khi đảo | | CSS (`box-shadow: inset`) |
| `border_color` | color | | theo chữ | Nâng cao, chỉ khi `border` = `custom` | CSS |
| `glass` | choice | none, soft, strong | hôm nay; `shelf`, `islands`, `menubar` mới: `none` | | Ảnh nền panel vẽ từ bar.svg, có viền kính như Cinnamon (mục 12, 16/12). Không làm mờ hình nền: Cinnamon cũng không |
| `autohide` | choice | như hôm nay | hôm nay; `menubar` mới: `false` | | XML |

Tương phản: `fg` = Tự động chọn `#1b1b1b` hay `#ffffff` theo nền (đã có `light()` trong engine). Với Màu khác mà tỉ lệ
tương phản dưới 4.5:1, cửa sổ hiện một dòng chữ phụ "Chữ khó đọc trên nền này" và vẫn cho chọn.

### 2.3 Thanh trên kiểu đảo

Hôm nay thanh trên chỉ có `menubar` (một dải như macOS) hoặc không có. Với bộ chung ở 2.2, `menubar` có thêm `style` =
`islands` / `floating`, `radius`, `float`. "Đảo ở dưới, đảo ở trên" khi đó là: thanh tác vụ `style` = `islands`, thanh
trên `style` = `islands`.

Kèm theo:
- Taskbar `position` = `top` khi có thanh trên: engine đã xử lý (thanh trên lùi lại, `under`). Giữ nguyên.
- Thanh trên có đồng hồ ở giữa (`clock_place`, khối 3) và chấm không gian làm việc (khối 3.3).

**Cinnamon:** mọi CSS của thanh hôm nay viết `.panel-bottom`. Đổi thành `.panel-@SIDE@`, với `SIDE` lấy từ `position`. Đảo
trên Cinnamon là panel trong suốt, ba vùng tô nền riêng: dùng được ở mọi cạnh ngang.

**Xfce:** đảo là ba panel. Đảo dưới dùng mã vị trí 8, 10, 4; đảo trên dùng ba mã góc trên tương ứng (Thử).

---

## 3. Mục trên thanh: mục nào, ở vùng nào, theo thứ tự nào

Hôm nay mỗi module có một `layout` cố định (trái, giữa, phải). Chỉ bật tắt được vài mục: `show_desktop`, `trash`,
`appname`, `start_here`, `tray_here`, và "Hôm nay".

### 3.1 Đổi chỗ từng mục

| Khoá | Kiểu | Giá trị | Mặc định | Xfce |
|---|---|---|---|---|
| `clock_place` | choice | `right`; `center`: đồng hồ một mình ở vùng giữa (đảo riêng khi thanh là đảo); Start và ứng dụng đang ở giữa thì dời sang trái | `right` | Đã làm (16/12) ở `bar`, `shelf`, `islands`, `menubar`. Xfce: plugin có `clock-2` (2.7.0) thì dùng `caramos-clock` (id 240), có ngày âm và lịch như Cinnamon; plugin cũ hơn thì dùng plugin clock của Xfce, không có ngày âm. Control Center tự ẩn đồng hồ của nó. Thanh liền: một panel trong suốt riêng đè lên giữa thanh (`disable-struts`); thanh đảo: đảo giữa. `caramos-clock` bỏ giờ khỏi viên trạng thái, nên "Ngày và âm lịch" ở giữa có thêm giờ phía trước. Plugin có `status-2` (2.8.0) thì giờ ở lại viên trạng thái (`status-time` = `keep`, `engine.xfce_status_time`), đồng hồ giữa chỉ còn ngày và ngày âm, như Cinnamon |
| `workspaces_place` | choice | `none`, `left` (sau nút Start), `right` (trước khay) | `none` | Đã làm (16/12), xem 3.3 |
| `tray_place` | choice | `right`, `left` | `right` | XML |
| `right_order` | choice | `caramos`: khay, máy in, thông báo, đồng hồ, Control Center, Góp ý (như hôm nay); `status_first`: trạng thái, pin, khay, thông báo, đồng hồ, Góp ý (như ảnh); `clock_last`: đồng hồ ở cuối, như Windows | `caramos` | Đã làm (16/12) ở `bar`, `shelf`, `islands`, `menubar`, `dock` ("Thứ tự góc phải", Nâng cao; `engine.RIGHT_ORDERS`). Xfce: đồng hồ nằm trong nút Control Center, nên `status_first` đưa cả đồng hồ lên đầu và `clock_last` giống `caramos` |

Một trình sửa đầy đủ (kéo thả từng mục giữa ba vùng) cần một kiểu lựa chọn mới (`items`) và một màn mới trong
customize.py. Đề xuất làm sau, khi bốn khoá trên chạy ổn: chúng đủ cho mọi bố cục chủ dự án nêu. Engine đã có sẵn
`moves` và `have` để bỏ hoặc dời mục.

Thanh nào cũng giữ nút Start. Danh sách ứng dụng tắt được bằng `tasks` ở "Nâng cao", mặc định bật (phần 13). Muốn
thanh gọn như ảnh mà vẫn giữ danh sách ứng dụng thì chọn `clock_place` = `center` và `align` = `left`.

### 3.2 Bên phải tách thành viên

Hôm nay bên phải trên Cinnamon gồm các applet: khay (`systray`, có biểu tượng bàn phím của Lotus), máy in, thông báo,
đồng hồ, Control Center, Góp ý & hỗ trợ.

Control Center là **một nút**. Nó chứa mọi biểu tượng trạng thái: không làm phiền, mạng, VPN, mic, âm lượng, pin và số
%. Trên thanh không có biểu tượng Bluetooth.

Cách vẽ hôm nay:
- shelf "3 đảo" và islands cổ điển: cả bên phải là một đảo;
- bar: từng applet, không nền.

| Khoá | Kiểu | Giá trị | Mặc định |
|---|---|---|---|
| `right_split` | choice | `one`: một đảo như hôm nay; `groups`: mỗi nhóm một viên (khay, trạng thái, pin, thông báo, đồng hồ, Góp ý); `each`: mỗi biểu tượng một viên | `one` |
| `pill_radius` | choice | `round`, `soft` (8 px), `square` | `round` |
| `pill_height` | int 24–40 px | | 32 |
| `pill_gap` | int 0–16 px | | 4 |
| `pill_color` | color | Tự động, năm màu, Màu khác | Tự động (`PILL` của shelf hôm nay) |
| `pill_pad` | int 4–16 px | lề trong viên | 12 (Nâng cao) |

Các khoá này có ở `shelf`, `islands`, `bar`, `menubar`. `dock` và `unity` không có.

**Cinnamon:** CaramOS Looks đã chép và vá applet Control Center (`apply.cc_copy`, bản "quick" và "tahoe"). Thêm một bộ
vá dùng chung cho mọi bản:
- gói mạng, VPN, mic, âm lượng và không làm phiền vào hộp `caramos-cc-chunk-status`;
- để pin trong `caramos-cc-panel-battery-box` (đã có) và gắn lớp `caramos-cc-chunk`;
- `applet-box` của Control Center thành trong suốt, mỗi hộp con là một viên;
- bấm vào viên nào cũng mở cùng bảng Control Center.

Khi `control-center` = `caramos` hay `win11` (hôm nay không chép) mà `right_split` khác `one`, CaramOS Looks chép một bản
chỉ có bộ vá này. Các applet khác đã là `applet-box` riêng, nên CSS tô từng cái được.

**Xfce:** khay, Góp ý và đồng hồ Xfce (3.1) là plugin riêng: CSS tô từng cái. Trạng thái và pin nằm chung một `GtkButton`
của plugin Control Center C (`cc-indicator.c`), nên cần C. Đặc tả `docs/xfce-plugin-spec-status.md`:
- tên CSS cho từng hộp con;
- thuộc tính `/plugins/plugin-5/chunks` (`one`, `groups`, `each`), plugin đọc và theo dõi;
- khi khác `one`, nút không vẽ nền; mỗi hộp con là một viên, vẫn mở cùng bảng.

**Đã làm (16/12):** `right_split` ("Viên ở góc phải": Như kiểu thanh, Mỗi nhóm một viên, Mỗi biểu tượng một viên) ở
`bar`, `shelf`, `islands`, `menubar`. Chưa làm: `pill_radius`, `pill_height`, `pill_gap`, `pill_pad`, `pill_color`
riêng (viên lấy màu viên của shelf, màu đảo của islands, thanh khác dùng màu chữ của thanh rất nhạt).
- Cinnamon: CSS sau CSS của thanh (`engine.right_split_css`). Mỗi applet bên phải là một viên, đảo bên phải bỏ nền. Bản
  chép Control Center tách nút (`_caramosChunks`, cùng lời gọi `_caramosStatus` với khoá `chunks`): `groups` là giờ, nhóm
  biểu tượng trạng thái, pin; `each` là từng biểu tượng.
  Bản chép không nối tín hiệu nào vào các biểu tượng: lần thử đầu có một hàm theo dõi `notify::visible`, và Cinnamon
  đổ vỡ trong hàng đợi toggle của cjs khi applet bị gỡ.
- Xfce: khi plugin có `status-2`, thuộc tính `chunks` và CSS của `.caramos-cc-chunk` (`engine.right_split_xfce_css`),
  đồng hồ và Góp ý cũng thành viên. Khay (16/12): mỗi biểu tượng là nút StatusNotifier (Lotus, phần lớn ứng dụng hôm
  nay) thành một viên như trên Cinnamon, ở cả hai chế độ. Biểu tượng XEmbed cũ (socket, như Mint Update) không có viên:
  CSS không tới được socket, và một viên bao cả khay làm các biểu tượng bị bóp (đã thử trên máy ảo).

### 3.3 Không gian làm việc

Hôm nay không có trên thanh nào. CaramOS có 4 không gian (`num-workspaces` = 4).

| Khoá | Kiểu | Giá trị | Mặc định |
|---|---|---|---|
| `workspaces` | choice | `dots`: chấm, chấm đang dùng dài hơn; `numbers`: số trong viên; `names`: tên không gian | `dots` (chỉ có tác dụng khi `workspaces_place` khác `none`) |
| `workspace_count` | choice | `system` (để như cài đặt), 1–10 | `system` (Nâng cao) |
| `workspace_empty` | switch | làm mờ không gian chưa có cửa sổ | bật |

**Đã làm (16/12):** `workspaces_place` và `workspaces` (`dots`, `numbers`) ở `bar`, `shelf`, `islands`, `menubar`.
Thanh trên có thì thanh dưới không thêm cái thứ hai. Chưa làm: `names`, `workspace_count`, `workspace_empty`.

**Cinnamon:** applet có sẵn `workspace-switcher@cinnamon.org` (id 25), `display-type` = `buttons` (`apply.WS`). Applet
đặt mỗi nút cao bằng panel, nên chấm (hay viên số) là nhãn `StLabel` bên trong nút; nút đang dùng là `:outlined`.

**Xfce:** plugin `pager` (id 250): `miniature-view` = false, `rows` = 1. CSS `#pager-250 button` vẽ chấm, chấm đang
dùng (`:checked`) tô đậm. Không dài hơn: pager xếp các nút rộng bằng nhau. `numbers`: nút của pager hiện tên không
gian, nên Tùy biến đặt tên chúng là "1", "2"... (xfwm4 `/general/workspace_names`, `xfce.write_workspace_names`); tên
cũ của tài khoản được giữ lại và trả về khi bỏ chọn, đổi giao diện khác hay về CaramOS.

**Xfce với plugin 2.14.0 (`workspaces-1`, 16/12):**
- Thay cho pager, ở đúng chỗ của nó (id 250), là mục `caramos-workspaces` của xfce4-caramos-plugin, với `style` là
  `dots` hoặc `numbers`.
- Mỗi không gian là một nút riêng, nên chấm đang dùng dài hơn (20 px) như trên Cinnamon. Không gian chưa có cửa sổ thì
  mờ hơn (`.caramos-ws-empty`).
- "Số" không còn đặt tên cho các không gian, vì plugin tự vẽ số.
- CSS (`#caramos-workspaces`) nằm trong `/*@if WS_ITEM@*/` ở `bar`, `shelf`, `islands`, `menubar`.
- Plugin tự vẽ chấm và viên bằng CSS ở ưu tiên ứng dụng. CSS của Looks nằm trong gtk.css của theme, ưu tiên thấp hơn,
  nên Looks chỉ đặt màu chữ của thanh (chấm theo `currentColor`) và độ mờ của không gian trống.
- Còn mở: viên số đang dùng mang màu chọn của theme, trong khi Cinnamon tô bằng màu chữ của thanh. Cần plugin hạ ưu
  tiên CSS của nó xuống dưới theme.
- Plugin cũ hơn thì vẫn dùng pager, kèm CSS và cách đặt tên như trên.
- Pager và `caramos-workspaces` dùng chung id. Vì vậy `xfce.write_panels` khởi động lại panel khi một mục của giao diện
  đổi loại dưới cùng id: xfce4-panel chỉ dựng plugin lúc khởi động.
- Cinnamon chưa làm mờ không gian trống (`workspace_empty` chưa làm).

---

## 4. Khay và trạng thái: một phần mới (`status`)

Hôm nay không có phần nào cho khay và các biểu tượng trạng thái. Đề xuất thêm một phần (slot) mới, **"Khay và trạng
thái"** (`status`), với một module `caramos`. Phần này có trên mọi kiểu và mọi thanh.

### 4.1 Biểu tượng nào hiện

| Khoá | Kiểu | Giá trị | Mặc định | Xfce |
|---|---|---|---|---|
| `show_network` | switch | | bật | C |
| `show_volume` | switch | | bật | C |
| `show_bluetooth` | choice | `never`; `on`: khi Bluetooth bật; `connected`: khi có thiết bị nối | `never` | C |
| `show_vpn` | choice | `active`: khi VPN đang nối; `never` | `active` | C |
| `show_mic` | choice | `active`: khi có ứng dụng ghi âm; `never` | `active` | C |
| `volume_percent` | switch | số % cạnh biểu tượng âm lượng | tắt | C |
| `tray_gap` | int 0–16 px | khoảng cách biểu tượng khay | hôm nay của từng thanh | CSS |
| `tray_icon` | int 16–24 px | cỡ biểu tượng khay | 16 (Nâng cao) | XML (`icon-size` của systray) |

Thứ tự và cách gộp: `right_order`, `right_split` ở 3.1 và 3.2.

**Đã làm (16/12):** phần "Khay và trạng thái" (`status`, module `caramos`), trang riêng sau Control Center. Các
biểu tượng là một lựa chọn kiểu `set` (`icons`: mạng, âm lượng, VPN, micro), cùng `volume_percent`. Chưa làm:
`show_bluetooth` (Cinnamon chưa có biểu tượng Bluetooth trên thanh), `tray_gap`, `tray_icon`. Trên Xfce, phần này
hiện khi plugin có `status-1` (`engine.XFCE_STATUS`, `xfce.write_status`).

### 4.2 Pin

Hôm nay: biểu tượng pin theo mức, kèm số "80%" luôn hiện. Đang sạc thì biểu tượng `battery-*-charging-symbolic`. Không
chỉnh được gì.

| Khoá | Kiểu | Giá trị | Mặc định |
|---|---|---|---|
| `battery_percent` | choice | `always`: luôn hiện số; `low`: chỉ khi pin yếu hoặc đang sạc; `never`: chỉ biểu tượng; `only`: chỉ số, không biểu tượng | `always` |
| `battery_charging` | choice | `icon`: biểu tượng có tia sét, như hôm nay; `green`: biểu tượng và số màu xanh khi sạc; `bolt`: tia sét nhỏ cạnh số, như macOS; `green_bolt`: cả hai | `icon` |
| `battery_low` | choice | `none`; `orange`: cam khi pin yếu; `red`: cam khi yếu, đỏ khi còn dưới một nửa mức yếu | `none` |
| `battery_low_at` | int 10–40 % | mức gọi là "yếu" | 20 (Nâng cao) |

Màu:
- xanh: `@success_color` của theme, đủ tương phản trên nền sáng và tối;
- cam: cam CaramOS `#e8930c`;
- đỏ: `@error_color`.

Máy không có pin thì các lựa chọn vẫn hiện, kèm chữ phụ "Chỉ có tác dụng trên laptop".

**Đã làm (16/12):** cả bốn khoá. Cinnamon: bản chép Control Center có thêm `_caramosStatus` và `_caramosBattery`
(`apply.CC_STATUS_PATCHES`). Chỉ những lựa chọn khác CaramOS mới được ghi vào lời gọi, nên mọi kiểu chọn nhanh vẫn
không chép Control Center. Màu nằm trong stylesheet của bản chép (`apply.CC_STATUS_CSS`): xanh `#3a9c5b`, cam
`#e8930c`, đỏ `#e5484d`; một màu cho cả thanh sáng và thanh tối. Tia sét là `caramos-cc-bolt-symbolic` của plugin, chép
vào `~/.local/share/icons/hicolor`. Chưa làm: chữ phụ "Chỉ có tác dụng trên laptop".

**Cinnamon:** bộ vá của bản chép Control Center (`_refresh`, `_panelBatteryLabel`, `_panelBatteryIcon`). Test trên máy ảo
bằng pin giả: thay `_readBatteryStatus` qua `org.Cinnamon.Eval`.

**Xfce:** C (`cc-indicator.c`: `battery_box`, `battery_label`). Đặc tả `docs/xfce-plugin-spec-status.md`:
- thuộc tính `battery-percent`, `battery-charging`, `battery-low`, `battery-low-at`, cùng giá trị như trên;
- tên CSS `.caramos-cc-battery-charging`, `.caramos-cc-battery-low`, `.caramos-cc-battery-critical`.

### 4.3 Khay của ứng dụng

Lotus (bàn phím) và các ứng dụng chạy nền có biểu tượng trong khay. `right_split` = `each` cho mỗi biểu tượng một viên.

- Cinnamon: CSS `.systray .applet-box`.
- Xfce: CSS trên plugin systray. Mỗi biểu tượng thành một viên riêng: Thử.

### 4.4 Thông báo

Hôm nay Cinnamon có applet thông báo: nó hiện khi có thông báo, kèm số (`showNotificationCount`). Thông báo hiện ở góc
trên phải.

| Khoá | Kiểu | Giá trị | Mặc định | Xfce |
|---|---|---|---|---|
| `notify_place` | choice | `top`; `bottom`: góc dưới phải, ngay trên thanh | `top` | XML (`xfce4-notifyd /notify-location`) |
| `notify_count` | choice | `number`: chuông có số, như hôm nay; `pill`: viên "3 thông báo mới"; `bell`: chỉ chuông | `number` | C (`cc-notifications.c`), trong đặc tả status |
| `notify_summary` | switch | viên nổi "11 thông báo mới" ngay trên thanh, như ảnh | tắt | C (đặc tả status) |

**Cinnamon:**
- `notify_place`: `org.cinnamon.desktop.notifications bottom-notifications`;
- `notify_count`: bản vá nhỏ của applet thông báo (nhãn đã có, chỉ đổi chữ);
- `notify_summary`: mã mới trong extension của CaramOS Looks (chủ dự án đã chọn làm, phần 13).

**Đã làm (16/12):**
- `notify_count` ("Thông báo mới trên thanh"): Như CaramOS (mặc định), Chuông có số, Chữ "3 thông báo mới", Chỉ chuông.
  - Cinnamon: "Như CaramOS" và "Chuông có số" để applet thông báo như cũ. Hai lựa chọn còn lại dùng bản chép có vá của
    applet (`apply.notif_copy`). "pill" thay chuông và số bằng chữ trong một viên (`.caramos-notify-pill`); "bell" chỉ
    còn chuông.
  - Xfce: "Như CaramOS" là mặc định của plugin (không đếm), nên CaramOS Xfce vẫn như cũ. Lựa chọn khác ghi
    `notify-count` của plugin và bật nhật ký của xfce4-notifyd (`/notification-log`, `/log-level` = `always`), vì plugin
    đếm từ nhật ký đó (`xfce.write_notify`).
- `notify_place` ("Thông báo hiện ở"): Như CaramOS (Cinnamon góc trên, Xfce góc dưới, migration 20261126200100), Góc
  trên bên phải, Góc dưới bên phải (`apply.set_notify_place`, `xfce.set_notify_place`).
- `notify_summary` ("Thẻ nhỏ báo thông báo mới", mặc định tắt):
  - Cinnamon: extension của CaramOS Looks dựng một thẻ nhỏ "3 thông báo mới" ngay trên thanh. Mép phải của thẻ thẳng
    với applet thông báo. Bấm vào thẻ thì mở applet.
  - Cinnamon không có thông báo "chưa đọc": applet giữ mọi thông báo đến khi xoá. Vì vậy thẻ đếm các thông báo đến sau
    lần cuối applet được mở.
  - Thẻ ẩn khi: không có thông báo mới, applet đang mở, một thông báo đang hiện trên màn hình, hoặc thông báo đang tắt.
  - Engine ghi tệp `~/.config/caramos/look/notify-summary` (chữ, sáng hay tối) sau khi đặt applet
    (`engine.NOTIFY_SUMMARY`). Tắt lựa chọn hoặc dùng giao diện của CaramOS thì tệp bị xoá.
  - Extension chỉ kiểm tra lại mỗi 2 giây trong lúc thẻ đang hiện.
  - Xfce: ghi `notify-summary` của plugin (status-1) và bật nhật ký của xfce4-notifyd như `notify_count`.
- **Còn mở:** lúc chụp ảnh cho `notify_summary` (16/12, máy ảo Cinnamon), Cinnamon tự khởi động lại một lần lúc 18:09:48,
  ngay sau khi Control Center nạp lại lúc đổi sang tối. Không có core, không có OOM, cinnamon-launcher không ghi mã
  thoát. Chạy lại đúng đường đó 32 lần (16 lần bật thẻ, 16 lần tắt) không lặp lại. Sẽ chạy lại đường đổi sang tối trên
  máy thật ở vòng cuối.
  - **Nguyên nhân có lẽ đã rõ (16/12, #192):** trong 20 lần đổi sáng/tối liền, Cinnamon tự khởi động lại đúng như vậy
    (không core, không mã thoát), ngay sau khi `fcitx5` khởi động lại để vẽ lại chữ V của Lotus, lúc Cinnamon còn đang
    nạp theme mới. #192 cho `fcitx5` chờ Cinnamon rảnh (`apply.wait_cinnamon_idle`); sau đó 40 lần đổi và áp liền không
    lặp lại.
- **Đổi sáng/tối nhanh hơn (16/12).** Trên máy ảo Cinnamon (llvmpipe), một lần đổi mất 19,9 s: 14,1 s là các lần chờ cố
  định (`settle`), phần còn lại là 28 lời gọi D-Bus tới Cinnamon, 24 lần chạy `gsettings` và nạp lại các applet. Giờ khi
  `engine.py` chạy (`apply.SKIP_SAME`):
  - Giá trị gsettings và cài đặt applet giống hệt thì không ghi lại. Bản sao applet giống hệt thì không nạp lại, cũng
    không chờ. Các lần chờ sau một lần nạp thật vẫn giữ nguyên, vì Cinnamon 6.6 từng đổ khi nạp lại applet liền nhau.
  - Chờ màu chữ của khay: extension báo đã nạp CSS mới (`Main.caramosLook.pending`), thay cho 2 s cố định. Màu đọc
    được thì nhớ theo theme, CSS và chỗ khay (`tray-colours.json`), lần sau không chờ nữa.
  - Bóng cửa sổ: cùng bảng, cùng Cinnamon thì không gửi lại (`shadows.json`).
  - `nemo-desktop` khởi động lại song song, chờ cái cũ tối đa 3 s rồi SIGTERM. Trước đây có lần chờ 10 s vì cái cũ còn bận
    từ lần đổi trước.
  - gsettings và xfconf ghi bằng Gio và D-Bus ngay trong tiến trình, không chạy `gsettings`, `xfconf-query` mỗi lần.
  - Lần khởi động lại `fcitx5` bị hết giờ không làm hỏng cả lần áp nữa.
  - Kết quả trên máy ảo, 20 lần đổi liền: `engine.py` xong sau 1,9–3,3 s trên Cinnamon (thường 2,3 s), 2,3–5,2 s trên
    Xfce. Pid Cinnamon, xfwm4 không đổi, không có tệp crash. 20 lần áp các kiểu liền nhau trên Cinnamon cũng vậy.
  - Người dùng thấy xong khi Cinnamon hết bận: khoảng 12–14 s sau lúc bấm, trước đây 25 s (có lần 48 s). Đo bằng các lời
    gọi `Eval` liên tiếp sau lúc bấm: lời gọi chờ khi Cinnamon còn vẽ lại.
  - **Còn lại trên Cinnamon:** đổi từng thứ một, Cinnamon bận: theme Cinnamon (`org.cinnamon.theme name`) 6–7 s, bộ
    biểu tượng 4 s (một lần 28 s), theme GTK 1,3–2,5 s, `nemo-desktop` 1,3 s. CSS của giao diện, hình nền và
    `color-scheme` gần như không tốn gì.
- **Đổi sáng/tối, vòng 2 (16/12).**
  - So với Cinnamon gốc trên cùng máy ảo: đổi Mint-Y-Aqua sang Mint-Y-Dark-Aqua (GTK, Cinnamon, cửa sổ) làm Cinnamon bận
    5,8–7,4 s. Theme của mình đổi cùng lúc như vậy bận 6,5–10,6 s, gần như nhau, đổi hay giữ bộ biểu tượng cũng thế.
    Bộ biểu tượng nào của mình cũng có `icon-theme.cache` mới.
  - Phần `engine.py` thêm vào: CSS của giao diện nạp hai lần (một lần với theme cũ khi tệp đổi, một lần khi theme mới
    vào). Giờ lúc đổi sáng/tối (`engine.run(css_late)`), CSS được ghi ngay sau theme Cinnamon nên chỉ nạp một lần.
    `nemo-desktop` cũng khởi động lại sau các theme, nên vào thẳng theme mới. Nó vẫn phải khởi động lại khi hình nền đổi,
    vì màu chữ dưới biểu tượng màn hình nền theo hình nền (chữ tối trên hình sáng), mà nó chỉ đọc `gtk.css` lúc khởi
    động. Khi sáng và tối dùng cùng hình nền thì không khởi động lại: `apply.desktop_css` bỏ qua các luật chỉ dành cho
    Control Center (`.caramos-cc-*`), vốn đổi theo sáng/tối.
  - Cinnamon hết bận sau 9,5–14,7 s (trung vị 10,9 s), trước vòng này khoảng 12,3 s, Cinnamon gốc khoảng 6,2 s.
  - **Cinnamon tự khởi động lại một lần** trong 20 lần đổi liền: không có core, ngay sau khi `fcitx5` khởi động lại
    (chữ V của Lotus) lúc Cinnamon còn đang nạp theme mới. Giờ `fcitx5` chỉ khởi động lại khi Cinnamon trả lời ngay 4 lần
    liền (`apply.wait_cinnamon_idle`, tối đa 20 s). Sau đó 20 lần đổi liền cách 3 s và 20 lần áp các kiểu liền nhau:
    pid không đổi, không có tệp crash. Vì vậy `engine.py` xong khi Cinnamon gần hết bận (3–7 s), và ô "Tối" của
    Control Center quay đến lúc đó.
  - **Xfce (16/12, vòng 2):** màu chấm và màu ứng dụng không ở phía trước của docklike giờ như nhau ở sáng và tối, lấy
    màu nằm giữa hai màu (`engine.dock_colour`). Trước đây hai màu khác nhau làm `xfce.write_panels` dừng rồi chạy lại
    xfce4-panel mỗi lần đổi (khoảng 1,3 s), vì docklike chỉ đọc tệp rc lúc khởi động. Mỗi kênh xfconf (trừ
    `xfce4-panel`, panel tự ghi khi khởi động) được đọc một lần, giá trị đã đúng, kể cả kiểu, thì không ghi lại.
    Một lần đổi giờ mất 0,9–1,6 s, đổi liền cách 4 s thì 1,2–3,2 s. Các giá trị xfconf sau khi đổi giống hệt bản trước.

---

## 5. Đồng hồ

Hôm nay `clock.format` có bốn giá trị: như CaramOS, `%H:%M`, `%a %e thg %m  %H:%M`, ngày âm. Kiểu CaramOS mới còn hiện giờ
trong viên trạng thái (control-center `quick`). Trên Xfce, phần Đồng hồ hiện khi xfce4-caramos-plugin có `clock-1` (2.4.0); với plugin cũ nó vẫn ẩn.

| Khoá | Kiểu | Giá trị | Mặc định |
|---|---|---|---|
| `format` | choice | giữ bốn giá trị cũ, thêm `custom` | `caramos` |
| `hours` | choice | `24`, `12` | `24` |
| `seconds` | switch | | tắt |
| `date` | choice | `none`, `weekday` ("T7"), `day` ("T7 16"), `short` ("16/12"), `long` ("T7 16 thg 12") | theo `format` |
| `lunar` | switch | ngày âm sau ngày dương | theo `format` |
| `custom` | text | chuỗi strftime, xem trước ngay dưới ô | `%a %d %H:%M` (Nâng cao) |
| `font` | choice | `system`, các phông của khối 9.2 | `system` |
| `bold` | switch | | tắt |
| `status_time` | switch | giờ trong viên trạng thái (chỉ khi Control Center là `quick`) | bật |

`hours`, `seconds`, `date`, `lunar` dựng ra chuỗi định dạng. Chọn một trong bốn giá trị cũ thì các khoá đó lấy theo giá
trị ấy, nên preset không đổi. `custom` cần một kiểu lựa chọn mới, `text`: tối đa 40 ký tự, chỉ ký tự in được, kiểm
bằng `GLib.DateTime.format` trước khi lưu.

Vị trí đồng hồ: `clock_place` ở 3.1.

**Xfce:** đồng hồ là của plugin C (Control Center, id 5). Từ `clock-1` (2.4.0), plugin nhận `clock-format`,
`clock-lunar`, `clock-seconds` (đặc tả `docs/xfce-plugin-spec-clock.md`); CaramOS Looks ghi chúng từ các khoá trên
(`engine.xfce_clock`, `xfce.write_clock`). Không cần plugin clock của Xfce nữa. Phông và đậm: CSS trên
`#clock-button label`.

---

## 6. Nút Start

Hôm nay chỉ module `khe` có lựa chọn: hình (14 kiểu và ảnh riêng) và cỡ. Trên Xfce không chỉnh được cỡ.

| Khoá | Kiểu | Giá trị | Mặc định | Xfce |
|---|---|---|---|---|
| `label` | choice | `none`; `start` ("Bắt đầu"); `apps` ("Ứng dụng"); `custom` | `none` | XML (Whisker `button-title`, `show-button-title`) |
| `label_text` | text | tối đa 16 ký tự | "Ứng dụng" (Nâng cao) | XML |
| `size` | int | đã có | đã có | CSS (`-gtk-icon-transform`, như shelf đang làm): bỏ `"xfce": false` |
| `plate` | choice | `none`, `circle`, `square` | `none` | CSS |

`caramos` (nút Start của CaramOS cổ điển) nhận `label` như trên.

Cinnamon: thiết lập `menu-label` của Cinnamenu.

**Đã làm (16/12):** `label` ("Chữ trên nút": Không có chữ, Bắt đầu, Ứng dụng) ở `khe` và `caramos`, chữ theo ngôn ngữ
của máy. Cinnamon: `menu-label` của Cinnamenu. `apply.MENU_KEYS` giữ chữ của tài khoản, "Không có chữ" trả lại chữ
đó. Xfce: khi plugin có `launcher-2`; caramos-launcher nhận `button-title` và `button-style` = `icon-text`, Whisker nhận
`button-title` và `show-button-title` (`xfce.write_start_label`). Chưa làm: `custom`, `label_text` (chưa có kiểu lựa
chọn chữ), `plate`.

---

## 7. Menu Start

Hôm nay `cinnamenu`, `launcher`, `launchpad` và `win11` không có lựa chọn nào.

| Khoá | Kiểu | Giá trị | Mặc định | Có ở | Xfce |
|---|---|---|---|---|---|
| `view` | choice | `grid`: lưới biểu tượng; `list`: danh sách chữ | kiểu hôm nay của từng module | cả bốn | Whisker: XML (`view-mode`); bảng ứng dụng C: C |
| `columns` | int 1–8 | số cột | hôm nay (`launcher` 5, `launchpad` 7...) | cả bốn | như trên |
| `icon_size` | choice | `none` (chỉ chữ, khi `view` = `list`), 16, 24, 32, 48, 64 | hôm nay | cả bốn | như trên |
| `place` | choice | `corner`: góc cạnh nút Start; `center`: giữa màn hình | hôm nay | `launcher`, `win11`, `cinnamenu` | Whisker: Không (luôn mở ở nút); C: C |
| `size` | choice | `small`, `normal`, `large` | `normal` | cả bốn | Whisker: XML (`menu-width`, `menu-height`); C: C |
| `recent` | switch | hàng "Mở gần đây" | hôm nay | `launcher`, `win11`, `cinnamenu` | Whisker: XML (`recent-items-max` 0); C: C |
| `groups` | choice | `folders`: thư mục theo nhóm (hôm nay); `sidebar`: cột nhóm bên trái; `flat`: không nhóm | hôm nay | cả bốn | Whisker: XML; C: C |
| `select` | choice | `fill`: tô nền; `outline`: viền 1 px màu nhấn | `fill` | cả bốn | CSS / C |
| `border` | choice | `none`, `hairline`, `accent` | hôm nay | cả bốn | CSS / C |
| `transparency` | int 0–40 % | | hôm nay | cả bốn | Whisker: XML (`menu-opacity`, cần compositor); C: C |
| `font` | choice | `system`, phông của khối 9.2 | `system` | cả bốn | CSS / C |

Chủ dự án (15/12) muốn mọi menu giữ ứng dụng theo nhóm. Vì vậy `groups` = `flat` chỉ có ở "Nâng cao", kèm chữ phụ. Ở
`view` = `list`, mỗi nhóm là một dòng tiêu đề, ứng dụng của nhóm chảy theo cột bên dưới. Tìm kiếm vẫn là danh sách phẳng.

**Cinnamon:**
- `cinnamenu`: thiết lập có sẵn của Cinnamenu (bố cục, cột, cỡ biểu tượng, nhóm);
- `launcher`, `launchpad`, `win11`: mã JS của CaramOS Looks, đọc lựa chọn từ một tệp JSON mà engine ghi cạnh `cinnamon.css`.

**Xfce:**
- Whisker (kiểu cổ điển và các kiểu khác): XML;
- bảng ứng dụng C (PR #199): đặc tả `docs/xfce-plugin-spec-launcher.md`.
- `cinnamenu` (Menu CaramOS), từ plugin 2.16.0 (`launcher-3`, CaramOS #215): caramos-launcher với `groups` = `sidebar`,
  4 cột, `group-icons`, `start-group` = `all`, `power-buttons` (`engine.cinnamenu_xfce`). Kiểu menu, Cỡ biểu tượng, Cỡ
  menu, "Gần đây" (`show-recent`) và "Bỏ nhóm" (`groups` = `flat`) ghi thành thiết lập của bảng. Plugin cũ hơn: Whisker
  như trước. CaramOS cổ điển giữ Whisker (lựa chọn ẩn `xfce_menu` = `whisker` trong preset): kiểu khôi phục phải cho
  người dùng Xfce đúng như hôm nay.

**Đã làm (16/12) ở `launcher` (Bảng ứng dụng CaramOS), kiểm trên máy ảo 1.5.4 cả hai bản:** `view`, `columns`,
`icon_size` (`auto` = theo kiểu bảng: 48 ở lưới, 24 ở danh sách; `none` chỉ ở danh sách), `place`, `size` (0,85 và 1,2
lần 624 x 656), `recent`, `groups` (`folders`, `sidebar`), `transparency` (0–40 %) và `flat` ("Bỏ nhóm", ở "Nâng cao",
thắng `groups`). Chỉ những khoá khác mặc định tới máy (`engine.launcher_options`), nên bảng như hôm nay không có gì mới
và preset không đổi.
- Cinnamon: engine ghi `~/.config/caramos/look/launcher.json` (`apply.LN_OPTIONS`), `launcher.js` đọc khi dựng bảng
  (áp dụng kiểu thì menu nạp lại). Cột, ô và biểu tượng tính như `ln_layout_compute()` của plugin C; tấm thư mục co
  theo cỡ biểu tượng. Độ trong suốt nằm trong CSS: 0,94 x (100 − %).
- Xfce: các khoá launcher-1 (`view`, `columns`, `icon-size`, `place`, `size`, `show-recent`, `groups`, `opacity` =
  100 − %) ghi ở `/plugins/plugin-1` khi nút Start là `caramos-launcher` và plugin có `launcher-1`
  (`xfce.write_launcher`), khoá về mặc định thì xoá. Không có `launcher-1` hay đang là Whisker: lựa chọn ẩn, không ghi
  gì.
- Plugin 2.7.0 (`launcher-1`): `groups` = `sidebar` với `show-recent` tắt thì nhóm đầu (CaramOS) không hiện ứng dụng;
  bấm sang nhóm khác rồi quay lại cũng vậy. Đã sửa ở plugin 2.9.0 (CaramOS #208). 1.6.0 có 2.9.0 trở lên, nên CaramOS
  Looks không cần chặn gì.
- **Đã làm (16/12) ở `launcher`, Cinnamon:**
  - `select`: "Mục đang chọn", `fill` (tô nền, như hôm nay) hoặc `outline` (viền 1 px xanh CaramOS);
  - `border`: "Viền bảng", `none`, `hairline` (như hôm nay) hoặc `accent` (xanh CaramOS);
  - `font`: "Phông chữ", ở "Nâng cao": `system` hoặc phông không đơn cách của khối 9.2.
  Cả ba chỉ là CSS (`style.css`, trong khối `@if`), không vào `launcher.json`. Ở mặc định, CSS giống hệt trước. Màu xanh
  là biến `LNMARK` của module, không bao giờ là cam: cam chỉ dành cho khế.
- **Xfce, `select`/`border`/`font` còn ẩn (`"xfce": false`).** Plugin nạp `launcher.css` ở mức
  `GTK_STYLE_PROVIDER_PRIORITY_USER + 1`, cao hơn `gtk.css` của CaramOS Looks (mức USER). Ở GTK 3, mức ưu tiên của
  provider thắng độ cụ thể của selector, nên CSS của CaramOS Looks không đè được. Để có ba lựa chọn này, plugin cần thêm
  thuộc tính ở `/plugins/plugin-1` (đề xuất tính năng `launcher-2`):
  - `select` (string): `fill`, `outline`. `outline` thì ô, dòng và nhóm đang chọn có nền trong suốt và viền 1 px màu
    `select-color`;
  - `border` (string): `none`, `hairline`, `accent`. `accent` thì viền bảng 1 px màu `select-color`;
  - `select-color` (string, `#rrggbb`): CaramOS Looks ghi `#2b6a44` (sáng) hoặc `#4f9a6c` (tối);
  - `font` (string): tên họ phông, rỗng là phông của hệ thống.
  Khi có `launcher-2`, ba lựa chọn đổi `"xfce"` thành `"launcher-2"` và `xfce.write_launcher` ghi thêm các thuộc tính
  này.
- **Đã làm (16/12) ở `cinnamenu` (Menu CaramOS):** "Kiểu menu" (lưới, danh sách), "Cỡ biểu tượng", "Cỡ menu" (nhỏ,
  vừa, lớn), "Nhóm Gần đây" (hiện, ẩn), mặc định "Như trong cài đặt", và "Bỏ nhóm" ở "Nâng cao", mặc định tắt. Preset
  không đặt sẵn lựa chọn nào. Mỗi lựa chọn là một cài đặt có sẵn của menu, chỉ đặt khi được chọn; bỏ chọn thì cài đặt
  cũ của tài khoản quay lại, trừ khi người dùng đã tự đổi trong cài đặt của menu (`follow_setting`).
  - Cinnamon (Cinnamenu): `applications-view-mode`, `apps-list-icon-size` 16/24/32 và `apps-grid-icon-size` 48/64/80,
    `custom-menu-width` × `custom-menu-height` 680×450, 800×530, 960×640, `show-recents-category`, `show-categories`.
  - Xfce (Whisker): "Kiểu menu" là `/view-mode`; `/launcher-icon-size` 1/2/3 (24, 32, 48 px); `/menu-width` ×
    `/menu-height` 400×440, 450×500, 560×620. "Nhóm Gần đây" và "Bỏ nhóm" ẩn (`"xfce": false`): Whisker chỉ ẩn "Recently
    Used" bằng `/recent-items-max` 0, cách này xóa luôn danh sách đã lưu; Whisker cũng không có cài đặt bỏ nhóm.
- **Đã làm (16/12) ở `launchpad` và `win11`, Cinnamon:**
  - Launchpad có "Số cột" (5 đến 9, mặc định 7), "Số hàng" (3 đến 6, mặc định 5), và "Bỏ nhóm" ở "Nâng cao".
  - Start kiểu Windows 11 có "Số hàng ứng dụng ghim" (1 đến 3, mặc định 3) và mục "Đề xuất" (6, 4, 2 tệp hoặc ẩn).
    Khi ít hàng hơn 3 + 3 của Windows, bảng thấp xuống cho vừa trang đầu. "Tất cả" và kết quả tìm cuộn trong chiều cao đó.
  - Engine chỉ ghi những lựa chọn khác mặc định, vào `~/.config/caramos/look/launchpad.json` và `winstart.json`
    (như `launcher.json`). JS đọc tệp mỗi lần mở.
  - Xfce: cả hai kiểu đều dùng Whisker (`XFCE_VIEW`), nên các lựa chọn này ẩn (`"xfce": false`). Nếu plugin có Launchpad
    hay Start kiểu Windows 11 riêng, các lựa chọn sẽ dùng cùng tên.

---

## 8. Control Center

Hôm nay `quick`, `tahoe`, `win11` và `caramos` không có lựa chọn nào. Trên Xfce cả phần Control Center bị ẩn.

| Khoá | Kiểu | Giá trị | Mặc định | Xfce |
|---|---|---|---|---|
| `tiles` | choice nhiều giá trị (`set`) | Wi-Fi, Bluetooth, VPN, Không làm phiền, Chế độ tối, Ánh sáng đêm, Chế độ nguồn, Chụp màn hình, Bàn phím ảo... | như hôm nay | C |
| `tile_order` | choice | `caramos`; `network_first`; `display_first` | `caramos` | C |
| `sliders` | choice | `top`, `bottom` | hôm nay (`quick`: dưới; còn lại: trên) | C |
| `transparency` | int 0–40 % | | hôm nay | CSS (cần compositor). Nếu popup GTK 3 không có visual RGBA: C |
| `radius` | int 0–24 px | | hôm nay | CSS |
| `date_footer` | switch | ngày và ngày âm ở cuối bảng | `quick`: bật | C |

`tiles` cần một kiểu lựa chọn mới, `set`: danh sách công tắc, lưu dạng mảng.

**Đã làm (16/12): `tiles` ("Ô trong bảng") ở cả bốn module, kiểm trên máy ảo 1.5.4.**
- Kiểu lựa chọn `set` đã có: trang hiện một hàng mở ra được, mỗi lựa chọn một công tắc, dòng phụ đếm "8/10 đang bật". Giá trị là mảng các ô đang bật, theo thứ tự của `choices`. Schema: mảng `uniqueItems`. Các kiểu lựa chọn cũ vẫn vẽ y như trước (test so với `tests/option-rows.json`). `right_order` và thứ tự cài đặt nhanh dùng lại được kiểu này.
- Mã ô giống plugin Xfce (`cc-tiles`): `wired`, `wifi`, `vpn`, `bluetooth`, `dark`, `night-light`, `power-mode`, `accent`, `dnd`, `taskbar`. Thứ tự cố định như hôm nay; mảng chỉ để lọc, không đổi thứ tự.
- Cinnamon: bản chép Control Center có thêm `_caramosTiles(...)`, cộng với bản vá `quick` hay `tahoe` nếu có. Ô tắt bị ẩn tại chỗ và giữ ẩn khi applet hiện lại (cắm dây mạng). Hàng không còn ô nào thì ẩn luôn. Ô `taskbar` là ô cuối của hàng: CaramOS Looks trong applet mới, Thanh tác vụ trong applet cũ. Bật đủ cả mười ô thì không chép, nên các look có sẵn không đổi.
- Xfce: plugin có `cc-tiles` thì nhận `/plugins/plugin-5/tiles`, mảng chuỗi các ô đang bật. Mảng rỗng ghi bằng Xfconf qua D-Bus, vì xfconf-query không tạo được mảng rỗng. Bật đủ, hay plugin không có `cc-tiles`, thì bỏ thuộc tính. **Đã làm (16/12):** plugin 2.10.0 (CaramOS #209) có `cc-tiles`. Với plugin này, trang Control Center hiện trên Xfce
  (`XFCE_SLOT_FEATURES`). Từ 20/12 trang có nhóm "Kiểu" như Cinnamon (chủ dự án: Xfce phải giống Cinnamon): plugin
  theo kiểu đang dùng qua `active.json`, `gtk.css` của từng kiểu vẽ nó; kính của tahoe còn thiếu (G2 trong
  `docs/system-design.md` mục 5). Dòng ở cột bên ghi "Như CaramOS" khi bật đủ,
  không thì ghi "5/10 ô". Plugin cũng nhận chuỗi rỗng `""` là không có ô nào. Mảng rỗng CaramOS Looks ghi đã được thử trên
  máy ảo với plugin 2.10.0: không ô nào hiện, thanh âm lượng vẫn còn. Kết quả giữ nguyên sau khi khởi động lại panel,
  và sau khi xfconfd đọc lại tệp XML.
- Chưa làm: `tile_order`, `sliders`, `transparency`, `radius`, `date_footer`; các ô mới (Chụp màn hình, Bàn phím ảo).

**Cinnamon:** bộ vá của bản chép Control Center, như 3.2.

**Xfce:**
- màu, bo góc, độ trong: CSS;
- ô nào, thứ tự, thanh trượt: C (đặc tả `docs/xfce-plugin-spec-control-center.md`);
- bốn module `quick`, `tahoe`, `win11`, `caramos` trên Xfce: chỉ khác màu và bo góc là làm được bằng CSS ngay.

---

## 9. Cửa sổ

### 9.1 Khung cửa sổ

Hôm nay viền, bo góc và thanh tiêu đề theo bộ theme. Các lựa chọn có: vị trí nút, phông tiêu đề (3 giá trị), bóng, phông
giao diện, cỡ chữ.

| Khoá | Kiểu | Giá trị | Mặc định | Xfce |
|---|---|---|---|---|
| `frame` | choice | `theme`; `line`: viền đặc | `theme` | Có |
| `frame_width` | int 1–4 px | | 1 | Có |
| `frame_color` | color | Tự động (màu nhấn khi cửa sổ đang dùng, xám khi không), Màu khác | Tự động | Có |
| `corner` | choice | `theme`, `square`, `round` (8 px), `rounder` (12 px) | `theme` | Góc trên |
| `titlebar` | choice | `on`; `thin` (thấp); `off` (không thanh tiêu đề: kéo bằng Alt + chuột, đóng bằng Alt + F4) | `on`; `off` ở Nâng cao, kèm dòng nhắc | `thin` |
| `title_buttons` | choice | `all`: thu nhỏ, phóng to, đóng; `close`: chỉ nút đóng; `min_close` | `all` | XML (`button_layout` của xfwm4) |
| `title` | choice | thêm `Be Vietnam Pro Medium 10`, `Noto Sans Bold 10`, `Noto Sans Mono Bold 10` (Ubuntu Sans thiếu chữ tiếng Việt, xem 9.2) | `caramos` | XML |

**Đã làm (16/12), kiểm trên máy ảo 1.5.4:** `frame`, `frame_width`, `frame_color`, `corner`, `titlebar` (`on`,
`thin`), trên cả hai bản. Chưa làm `titlebar` = `off`.

**Cinnamon:** Muffin 6.6 không đọc `metacity-1` nữa. Cinnamon-Delight không có tệp XML metacity nào, và đổi
`org.cinnamon.desktop.wm.preferences theme` không làm khung đổi. `~/.config/gtk-3.0/gtk.css` cũng không có tác dụng với
khung. Muffin vẽ khung bằng CSS của theme GTK (`gtk-theme`): `.ssd decoration`, `.titlebar.default-decoration`,
`button.titlebutton`. Vì vậy `look/frames.py` dựng `~/.local/share/themes/<theme>-CaramOS-Looks-<8 ký tự>`:
- `gtk-3.0/gtk.css` (và `gtk-dark.css` nếu có) `@import` CSS của theme rồi thêm phần khung:
  - viền: `box-shadow: 0 0 0 Npx` trên `.ssd decoration`, `:backdrop` màu xám;
  - góc: `border-radius` của `decoration` và thanh tiêu đề (và nút đóng của kiểu Windows);
  - thanh thấp: `min-height` 20 px cho thanh tiêu đề và nút;
  - cửa sổ phóng to hay xếp cạnh không có viền, không bo góc.
- `gtk-3.0/thumbnail.png` và các thư mục khác (`gtk-4.0`, `gtk-2.0`...) là liên kết tới của theme. Không có thư mục
  `cinnamon`: theme màn hình chính giữ tên cũ.
- Theme này là `gtk-theme` và theme cửa sổ. Mỗi khung có một tên riêng, vì GTK chỉ đọc một theme một lần cho mỗi tên
  trong cả phiên. Bản 1.6.0 chỉ có hai tên (`-1` và `-2`), nên từ lần đổi thứ ba cửa sổ hiện lại khung cũ. Tệp
  `.caramos-frame` ghi khung đã dựng, nên áp lại cùng khung không dựng lại.
- Cửa sổ đang mở: Muffin chỉ dựng lại khuôn cắt góc khi cỡ cửa sổ đổi. Extension của giao diện gọi việc đó 300 ms, 1 giây
  và 3 giây sau khi theme GTK đổi (`newCorners`). Gọi trong 150 ms đầu thì khuôn vẫn là của theme cũ (máy thật, 23/12).

Chỉ khung do Muffin vẽ (`.ssd`) thay đổi. Ứng dụng tự vẽ thanh tiêu đề (header bar GTK, libadwaita) giữ nguyên.

Kiểm trên máy ảo 1.5.4 (16/12), có khung so với không khung:
- Control Center: lớp sáng/tối, màu nhấn và ô "Chế độ tối" như nhau (`caramos-dark-CaramOS-Looks-*` vẫn là tối,
  `Cinnamon-Delight-CaramOS-Looks-*` vẫn là sáng). Tên giữ tên theme ở đầu, nên chữ "dark" và "Cinnamon-Delight" vẫn
  còn. Update Center (`prefers_dark`) cũng đọc chữ "dark" trong tên.
- Cài đặt > Giao diện: thêm một mục `<theme>-CaramOS-Looks-*` trong nhóm của theme, có ảnh của theme, và đang được chọn.
  Không ẩn được: Cài đặt liệt kê mọi thư mục có `gtk-3.*/gtk.css`, không đọc `Hidden`. Không có mục ở "Màn hình chính".
- "CaramOS cổ điển" và tắt khung: `gtk-theme` về đúng tên theme, bản chép bị xoá. Hoàn tác về đúng giao diện trước.
- Chọn theme khác trong Cài đặt > Giao diện khi khung đang bật (Cài đặt chỉ đổi `gtk-theme`), kể cả chọn lại theme gốc
  không có khung: CaramOS Looks coi là tự đổi (`engine.HAND` có `windows`, chỉ trên Cinnamon), báo "Bạn đã tự đổi Cửa sổ
  ngoài CaramOS Looks". Lần áp dụng sau giữ theme đó, không vẽ khung, trừ khi chọn lại Cửa sổ trong CaramOS Looks hay
  bấm "Theo kiểu". Extension của giao diện thấy `gtk-theme` đổi thì chạy `engine.py frames-unused`: bản chép không dùng
  nữa bị xoá ngay, theme cửa sổ về tên theme GTK. Khi đăng nhập không có gì đặt lại theme. Công tắc sáng/tối của
  Control Center cũng giữ theme tự chọn, như với icon tự chọn.
- Tên `<theme>-CaramOS-Looks-*`: giữ dấu gạch, không đổi sang `<theme> (CaramOS Looks)`. Tên có dấu cách dễ làm hỏng
  các script không đặt tên trong ngoặc kép (như lỗi WPS với "Màn hình nền"), và vẫn cần đổi tên để trình quản lý cửa sổ
  đọc lại theme.
- Flatpak: bản cài mới không có ứng dụng Flatpak nào. Theme của CaramOS (Cinnamon-Delight, caramos-light/dark) không có
  bản `org.gtk.Gtk3theme.*`, nên ứng dụng Flatpak GTK 3 vốn đã dùng Adwaita, có khung hay không cũng vậy. Mở
  `xdg-data/themes` cho Flatpak không giúp được: `@import` trỏ tới `/usr/share/themes` của máy, trong sandbox không có.

"Màu viền" Tự động: màu nhấn của kiểu cửa sổ khi cửa sổ đang dùng, xám khi không. Kiểu "CaramOS cổ điển" có màu nhấn
cam, nên dùng xanh CaramOS (cam chỉ dành cho khế).

`title_buttons` trên Cinnamon: `org.cinnamon.desktop.wm.preferences button-layout`.

**Xfce:** `frames.xfwm4()` chép ảnh xfwm4 của theme sang `<theme>-CaramOS-Looks-<8 ký tự>` rồi vẽ lại bằng Pillow:
- viền: ảnh cạnh trái, phải, dưới rộng N px, màu viền; N hàng trên cùng của thanh tiêu đề và các nút, mép ngoài của hai
  góc trên cũng vậy, nên viền đi trọn quanh cửa sổ;
- góc: hai ảnh góc trên được vẽ lại, bo tròn (điểm ngoài cung trong suốt, xfwm4 cắt khung theo đó) hoặc vuông. Ảnh góc
  hẹp hơn bán kính thì được nới ra. Viền đi theo cung;
- thanh thấp: ảnh thanh tiêu đề, góc trên và nút cao 22 px. Ảnh thanh tiêu đề bỏ phần giữa, giữ mép trên và dưới; ảnh nút
  cắt đều trên dưới, giữ hình nút ở giữa.

Hai góc dưới vẫn vuông trên Xfce: ảnh góc dưới cao bằng viền dưới (vài px). Muốn bo thì viền dưới phải dày bằng bán
kính, thành một dải khung dày dưới cửa sổ. Ảnh `.xpm` được đổi sang `.png` trước khi vẽ.

### 9.2 Phông chữ

Hôm nay `windows.font` (phông giao diện) có: như trong cài đặt, Be Vietnam Pro, Noto Sans, Ubuntu Sans, Ubuntu, DejaVu Sans,
Liberation Sans. Không có phông monospace.

CaramOS 1.5.4 có sẵn hai phông monospace đủ mọi chữ tiếng Việt (kiểm bằng `fc-list` trên máy ảo 1.5.4, 16/12):
- **Noto Sans Mono**;
- **Liberation Mono**.

Ubuntu Sans Mono, Ubuntu Mono và DejaVu Sans Mono thiếu một số chữ (ả, ẳ, ồ, ủ...): chữ thiếu lấy từ phông khác, nhìn
lệch. Không đưa vào danh sách. Ubuntu Sans và Ubuntu (phông giao diện) cũng thiếu như vậy: điều phối quyết bỏ khỏi
`windows.font` (16/12). Look đã lưu với hai phông này vẫn dùng được (`retired` trong `module.json`), chỉ không còn trong
danh sách để chọn.

Kho Ubuntu 24.04 có thêm, chưa cài:
- `fonts-jetbrains-mono` 2.304;
- `fonts-firacode` 6.2;
- `fonts-ibm-plex` 6.1.1;
- `fonts-cascadia-code` 2102.03.

Phông nào cũng phải kiểm đủ dấu tiếng Việt bằng `fc-query` trước khi thêm:
- phông có sẵn: kiểm trên máy ảo, rồi thêm vào `VIETNAMESE_FONTS` trong `tests/test_looks.py`; test đòi mọi phông có trong
  danh sách chọn đều nằm ở đó;
- phông tải về: `tools/packs.py` kiểm từng tệp bằng `fc-query` khi dựng bộ phát hành, thiếu một chữ là dừng.

Kết quả kiểm 16/12: JetBrains Mono và IBM Plex Mono đủ; Fira Code thiếu ơ, ư và phần lớn chữ có dấu nên không đưa vào.
Cascadia Code chưa kiểm.

| Khoá | Giá trị | Mặc định | Xfce |
|---|---|---|---|
| `windows.font` | thêm `Noto Sans Mono`, `Liberation Mono` | `system` | XML (`/Gtk/FontName`) |
| `windows.mono_font` | phông monospace của hệ thống (Terminal, mã nguồn): các phông trên | `system` | XML (`/Gtk/MonospaceFontName`) |
| thanh `font` | `system` (theo phông giao diện), cùng danh sách | `system` | CSS |
| menu Start `font` | như trên | `system` | Whisker: CSS; C: C |
| đồng hồ `font` | như trên | `system` | XML |

JetBrains Mono và IBM Plex Mono: tải về khi người dùng chọn, qua bộ tải về của CaramOS Looks, như chủ dự án đã quyết
(phần 13):
- `catalog/jetbrains-mono.json`, `catalog/ibm-plex-mono.json` ghim gói Ubuntu 24.04 và SHA-256 của gói;
- bộ `fonts/caramos-…` cài vào `~/.local/share/fonts`, không cần sudo; phòng máy: `/usr/local/share/fonts`;
- chưa tải được (không mạng) thì kiểu cửa sổ vẫn áp dụng, phông là phông của tài khoản cho tới lần sau.

Giấy phép theo tệp copyright của gói: JetBrains Mono Apache-2.0 (gói Ubuntu ghi vậy), IBM Plex Mono OFL-1.1.

Đường tải về được test với bản phát hành giả có chữ ký thử (`tests/test_download.py`). Bản phát hành mới nhất của
caramos-looks chưa có hai bộ `fonts/`: chọn hai phông này trước 1.6.0 thì CaramOS Looks báo bản phát hành chưa có bộ đó.
**Bước của bản phát hành 1.6.0:** sau khi gắn tag caramos-looks, chọn JetBrains Mono trên máy ảo, xem nó tải thật về
`~/.local/share/fonts/caramos-jetbrains-mono` và Terminal đổi phông.

---

## 10. Hình nền và màn hình nền

Hôm nay chỉ có một lựa chọn: tệp ảnh (của CaramOS hoặc ảnh riêng).

| Khoá | Kiểu | Giá trị | Mặc định | Xfce |
|---|---|---|---|---|
| `fit` | choice | `zoom` (phủ kín), `scaled` (vừa khung), `centered`, `stretched`, `spanned` (trải nhiều màn hình) | `zoom` | XML (`image-style`) |
| `blur` | choice | `none`, `soft`, `strong` | `none` | CSS không cần: ảnh mờ dựng bằng Pillow, cả hai bản |
| `dim` | int 0–60 % | làm tối ảnh | 0 | như `blur` |
| `dark_file` | file | ảnh riêng cho chế độ tối | theo kiểu | XML |
| `slideshow` | choice | `off`; `folder`: đổi ảnh trong một thư mục | `off` | XML (`backdrop-cycle-enable`) |
| `slideshow_every` | choice | 5 phút, 15 phút, 1 giờ, mỗi ngày | 15 phút | XML |
| `icons` | switch | biểu tượng trên màn hình nền | bật | XML (`xfce4-desktop /desktop-icons/style`) |
| `icon_size` | choice | `system`, `small`, `normal`, `large` | `system` | XML (`/desktop-icons/icon-size`) |

`blur` và `dim`: engine dựng ảnh một lần vào `~/.local/share/caramos/look/wall-<mã>.jpg` (Pillow, đã có trong CaramOS), mỗi
lần đổi thì xoá ảnh cũ. Ảnh 4K làm mờ mất khoảng 1–2 giây; làm trong luồng phụ.

Tắt `icons` thì Thùng rác và App Center trên màn hình nền cũng ẩn. Chữ phụ nói rõ điều này.

Đã làm (16/12): `slideshow` (một khoá, gộp `slideshow_every`: `off`, 5, 15, 60, 1440 phút; đổi giữa các ảnh trong
thư mục của ảnh đang chọn; khi bật thì làm mờ và làm tối không áp dụng vì màn hình nền hiện chính các ảnh gốc; ảnh do
trình chiếu đổi không bị coi là người dùng tự đổi), `dark_file` (mặc định `""`, ô "Như ảnh trên"; công tắc sáng/tối của Control Center chạy lại giao diện
nên đổi ảnh theo), `blur`, `dim` (`look/wallimg.py`: ảnh dựng một lần vào `~/.config/caramos/look/build/wall`, cao 1080 px
khi làm mờ; cùng thông số lần sau chỉ kiểm tệp có đó), `fit` và `icons`. `fit` có thêm giá trị mặc định `system` (như trong cài đặt), giống "Phông chữ": giao
diện không đụng tới cài đặt của tài khoản cho tới khi người dùng chọn, bỏ chọn thì trả lại (`apply.follow_setting`).

**Cinnamon:**
- `fit`: `org.cinnamon.desktop.background picture-options`;
- trình chiếu: `org.cinnamon.desktop.background.slideshow` (`image-source` = `directory://` thư mục của ảnh, `delay`,
  `slideshow-enabled`); Xfce: `backdrop-cycle-enable`, `backdrop-cycle-period` 1 (phút), `backdrop-cycle-timer`;
- `icons`: `org.nemo.desktop desktop-layout` (`false::false`); Nemo 6 không đọc `show-desktop-icons` nữa.
- `icon_size` (Đã làm 16/12, "Cỡ biểu tượng trên màn hình nền": Như trong cài đặt, Nhỏ, Vừa, Lớn): Nemo không có
  gsettings cho cỡ biểu tượng màn hình nền. Menu "Kích thước biểu tượng" của nó ghi `nemo-icon-view-zoom-level` (2, 3,
  4: 32, 48, 64 px) vào nhóm `[desktop-monitor-N]` của `~/.config/nemo/desktop-metadata`, và nemo-desktop chỉ đọc khi
  khởi động. Engine sửa đúng dòng đó ở mọi màn hình trước khi chạy lại nemo-desktop (lần áp dụng nào cũng chạy lại),
  phần còn lại của tệp giữ nguyên. Xfce: `/desktop-icons/icon-size` 32, 48, 64. Cả hai theo `follow_setting`.

---

## 11. Biểu tượng, con trỏ, Tệp, Hôm nay

| Phần | Hôm nay | Đề xuất | Mặc định | Xfce |
|---|---|---|---|---|
| Biểu tượng | chỉ chọn bộ | `folder_color`: màu thư mục (bộ nào có biến thể màu: Papirus, Fluent, CaramOS/Tela) | theo bộ | XML |
| Con trỏ | `size` | `accessibility_size`: thêm 64, 96 cho người nhìn kém | `mouse` | XML |
| Tệp | không có | `view`: biểu tượng, danh sách, gọn; `icon_size`: nhỏ, vừa, lớn; `sidebar`: hiện, ẩn; `path`: nút, ô gõ | theo module (`finder`, `explorer` đặt sẵn một số) | XML (Nemo dùng chung trên Xfce) |
| Hôm nay | không có | `lunar`: hiện, ẩn ngày âm; `weekday`: đầy đủ, ngắn | hiện, đầy đủ | C (Xfce không có applet "Hôm nay"; plugin C có sẵn `cc-lunar.c`; đặc tả `docs/xfce-plugin-spec-today.md`) |

**Đã làm (16/12): Tệp, cả ba module, kiểm trên máy ảo 1.5.4 cả hai bản.**
- Bốn lựa chọn đều có "Như trong cài đặt" (mặc định), nên các preset không đổi:
  - `view`: biểu tượng, danh sách, gọn;
  - `icon_size`: nhỏ, vừa, lớn;
  - `sidebar`: hiện, ẩn;
  - `path`: nút bấm, ô gõ địa chỉ.
- Nemo trên cả hai bản, qua gsettings: `default-folder-viewer`, `default-zoom-level` của từng kiểu xem, `start-with-sidebar`, `show-location-entry`.
- Xfce còn có Thunar: thư mục mở bằng Nemo (`xdg-mime`, biểu tượng "Files"), nhưng Thunar có sẵn, chạy nền và là FileManager của Xfce (`helpers.rc`). Thunar nhận `/last-view`, `/last-*-view-zoom-level`, `/last-side-pane` (`void` là ẩn) và `/last-location-bar`.
- Mỗi giá trị chỉ được ghi khi đang chọn. Bỏ chọn thì giá trị cũ của tài khoản quay lại, trừ khi người dùng đã tự đổi sau đó (`follow_setting`).
- Đã chốt (16/12): preset và module (`finder`, `explorer`) không đặt sẵn lựa chọn nào của Tệp. Đổi look không được đổi cách thư mục mở ra; mọi preset giữ "Như trong cài đặt".

**Đã làm (16/12): Hôm nay (Cinnamon), kiểm trên máy ảo 1.5.4.**
- `lunar` (switch "Ngày âm lịch", mặc định bật). Tắt thì chỉ còn dòng ngày; hình trăng vẫn còn.
- `weekday` ("Thứ": `full` "Thứ Tư", `short` "T4"; tiếng Anh Wednesday/Wed).
- Lựa chọn khác mặc định được ghi vào `~/.config/caramos/look/today.json`, applet đọc khi khởi động. Đổi lựa chọn thì applet nạp lại. Để mặc định thì không có file, nên các preset không đổi.
- Xfce: trang Hôm nay vẫn ẩn. Đặc tả cho plugin C ở `docs/xfce-plugin-spec-today.md` (16/12): plugin mới `caramos-today`
  (id 241, tính năng `today-1`) với hai thuộc tính `lunar` (bool) và `weekday` (`full`, `short`). Ô này vẽ như applet
  Cinnamon và bấm vào thì mở lịch của plugin. Khi plugin có `today-1`, CaramOS Looks mở trang Hôm nay và ghi hai thuộc
  tính đó. Việc đặt ô vào đầu thanh thuộc phần bố cục thanh.
- **Đã làm (16/12):** khi plugin có `today-1`, thanh kiểu Windows trên Xfce có `caramos-today` (`engine.XFCE_TODAY`,
  id 270) ở đầu thanh, trước Start và các ứng dụng, như trên Cinnamon. Với "Căn trái", ô này nằm ở đầu góc phải.
  Chọn "Không có" ở trang Hôm nay thì thanh như cũ. Đã kiểm trên máy ảo Xfce 1.5.4 với plugin 2.11.0.

---

## 12. Xfce: những gì hôm nay bị tắt

| Bị tắt hôm nay | Làm được bằng | Ghi chú |
|---|---|---|
| Phần Đồng hồ | Đã làm (16/12) khi plugin có `clock-1` (xfce4-caramos-plugin 2.4.0): đồng hồ của plugin C nhận `clock-format`, `clock-seconds` (`engine.xfce_clock`) | Như CaramOS và Ngày và âm lịch: plugin tự vẽ như hôm nay (viên ngày và âm lịch đọc từ `active.json`). Máy còn plugin 1.x: phần này vẫn ẩn. Các khoá mới của khối 5 (`date`, `lunar`, `custom`...) làm cùng lúc trên hai bản. |
| Phần Hôm nay | C | đặc tả riêng (khối 11) |
| Phần Control Center | CSS cho màu, bo góc, độ trong; C cho ô và thứ tự | khối 8 |
| Cỡ nút Start (`start-button.size`) | Đã làm (16/12): CSS (`-gtk-icon-transform` theo cỡ icon của panel giữ nút Start) | Preset Xfce đổi theo Cinnamon: mac 16 → 18 px, unity 48 → 32 px; win và caramos không đổi |
| `bar.float`, `glass`, `shelf.float` và `shelf.radius`, Thanh trên "Một dải nổi" (`menubar.style` = `floating`, `menubar.radius`) | Đã làm (16/12): ảnh nền panel. Xem "Dải nổi trên Xfce" ngay dưới bảng | `shelf.radius` chỉ có tác dụng khi kệ cách mép (dải nổi). Kệ sát mép thì cả hai bản đều không thấy bo góc (máy ảo 16/12) |
| `dock.trash`, `unity.trash` | Đã làm (16/12): XML, plugin launcher id 230 (`engine.XFCE_TRASH`) mở `caramos-trash-xfce.desktop` (Thunar, `trash:///`) | Biểu tượng không tự đổi giữa thùng đầy và thùng rỗng. Preset mac và unity trên Xfce có Thùng rác như trên Cinnamon. |
| `menubar.appname` | Đã làm (16/12) khi plugin có `appname-1` (xfce4-caramos-plugin 2.6.0): plugin `caramos-appname` id 260 (`engine.XFCE_APPNAME`) ngay sau nút Start | Không có `appname-1`: hai lựa chọn ẩn, thanh như cũ. Đánh dấu `"xfce": "appname-1"` (`engine.xfce_off`): lựa chọn có trên Xfce khi plugin có tính năng đó |
| `menubar.bold` | Đã làm (16/12): thuộc tính `bold` của plugin, và `font-weight` trong CSS của Looks | Panel của theme có thể đã cho chữ đậm sẵn, nên CSS ghi rõ độ đậm |
| Dock đúng giữa màn hình khi không có Thanh trên | Đã làm (16/12): ba panel như Đảo CaramOS, Dock ở giữa, icon của Dock tự nhỏ lại cho vừa màn hình | Lúc áp giao diện, `xfce.dock_fit` đọc bề rộng màn hình. Nó chừa chỗ cho số pin cộng 6 app đang mở. Khi có thêm app mở, Dock không tự nhỏ lại: đổi cỡ icon cần khởi động lại panel. Ở 1366 px, giờ dài của plugin hôm nay buộc icon nhỏ (24 px). Khi plugin có `clock-1`, khối 5 ghi `clock-format` gọn như Cinnamon, rồi hạ `engine.XFCE_DOCK_SIDE`. |

### Dải nổi trên Xfce (16/12)

Cinnamon vẽ dải nổi và viền kính bằng hình của module (bar.svg, strip.svg) cắt chín mảnh (`border-image`). Xfce không
vẽ được như vậy: xfce4-panel không vẽ nền CSS cho khung chứa plugin, không vẽ cho separator giãn, và bỏ qua `padding`
của cửa sổ panel lẫn `margin` của plugin (đã thử trên máy ảo). Cách làm:

1. **Ảnh nền panel.** Module ghi `"xfce": {"strip"}` (khi nào bật, hình nào, đầu dải rộng bao nhiêu). Looks vẽ hình đó
   bằng librsvg (GdkPixbuf), kéo dài phần giữa cho bằng bề ngang màn hình (`wallimg.strip`), rồi đặt làm ảnh nền panel
   (`background-style` 2). Panel vẽ ảnh dưới mọi thứ, kể cả khoảng trống giữa các plugin. Lề trong suốt cần
   compositor của xfwm4 (CaramOS bật sẵn).
2. **Plugin chạy riêng** (wrapper-2.0: khay, docklike, Whisker). Panel đưa ảnh nền cho cả các plugin này, nhưng chúng
   vẽ ảnh tính từ mép trái của chính mình, nên dải "bắt đầu lại" ở khay. Không có cài đặt nào để dời ảnh.
   - Một dòng cố định trong `~/.config/gtk-3.0/gtk.css` của Looks bỏ ảnh đó: `#XfcePanelWindowWrapper {
     background-image: none; }`. CSS của wrapper ở mức ứng dụng, chỉ mức người dùng mới thắng. Dòng này chỉ có khi
     một thanh có dải, và không đổi theo màu, nên ứng dụng đang mở không phải nạp lại CSS mỗi lần áp.
   - Lớp theme của Looks vẽ dải dưới con của plugin (`#systray-3 > *`, `#docklike-2 > *`): cột giữa 1 px lặp lại,
     hoặc đầu dải khi plugin nằm ở một đầu thanh. Whisker không có hộp nào quanh nút, nên chính nút vẽ dải: lề của nó
     thành viền trong suốt, màu khi trỏ vào là một lớp nằm trên dải (góc vuông).
   - Ép systray chạy trong panel bằng một bản `.desktop` trong `~/.local/share` không được: panel đọc bản hệ thống.
3. **Nút ở trong dải.** Panel cao thêm 2 × `float`. Lề trên dưới của các nút cộng thêm `float`. Plugin đầu và cuối
   thanh lùi vào `float` + 4 px. docklike vẽ dấu ứng dụng đang mở ở mép panel, tức là dưới dải, nên trên dải cách mép
   Looks tắt dấu của docklike và vẽ dấu bằng CSS (`open_group`, `active_group`).
4. **Chưa làm, để sau 1.6.0:**
   - Kính mờ thật (làm mờ hình nền dưới thanh, `wallimg.region`). Cinnamon không làm mờ, nên đây là phần vượt Cinnamon.
   - Bản vá xfce4-panel cho wrapper dời ảnh theo vị trí plugin trên panel. Có bản vá thì mục 2 bỏ được, và kính mờ thật
     mới làm được (ảnh mờ thay đổi theo chiều ngang).
   - Màn hình HiDPI (scale 2): ảnh vẽ theo điểm ảnh logic, chưa thử.

## 13. Chủ dự án đã quyết (16/12)

1. **Thanh không có danh sách ứng dụng: được tắt.**
   - Lựa chọn `tasks` (switch) ở "Nâng cao" của mọi thanh, mặc định bật. Mọi kiểu chọn nhanh giữ danh sách ứng dụng.
   - Khi tắt, màn chọn nói rõ: "Bấm phím Super để mở ứng dụng, Alt + Tab để đổi cửa sổ."
   - `ESSENTIAL` của engine đổi thành: thanh phải có nút Start; danh sách ứng dụng chỉ bắt buộc khi `tasks` bật.
   - **Đã làm (16/12):** "Ứng dụng trên thanh" ở `bar`, `shelf`, `islands`, `dock`, `unity`. Tắt thì CaramOS Looks ghi
     tệp `~/.config/caramos/look/no-tasks` (`engine.NO_TASKS`): `engine.broken`, `xfce.bars_broken` và extension của
     CaramOS Looks thấy tệp đó thì không coi thanh thiếu danh sách ứng dụng là hỏng. Dock chỉ còn Thùng rác thì bỏ
     đường kẻ trước nó. Trên Cinnamon, pin của thanh tác vụ giữ nguyên trong tệp thiết lập của nó, chờ giao diện sau.
2. **Phông monospace: tải về khi cần, qua bộ tải về của CaramOS Looks.**
   - Không cài sẵn trong caramos-ota.
   - Ưu tiên phông Ubuntu đóng gói (`fonts-jetbrains-mono`, `fonts-firacode`, `fonts-ibm-plex`): lấy tệp phông từ gói,
     đưa vào bộ phát hành của CaramOS Looks như các bộ icon và theme (`catalog/`), cài vào `~/.local/share/fonts`, không
     cần sudo.
   - Phông có sẵn trong CaramOS đủ chữ tiếng Việt (Noto Sans Mono, Liberation Mono) dùng ngay, không tải (xem 9.2).
3. **Tên ứng dụng đang dùng trên thanh trên của Xfce (`menubar.appname`): viết trong plugin C**, không dùng
   `xfce4-windowck-plugin`. Đặc tả `docs/xfce-plugin-spec-appname.md`.
4. **Viên "N thông báo mới": làm.** Lựa chọn `notify_summary` trong phần "Khay và trạng thái", mặc định tắt.

## 14. Thứ tự làm

Mỗi khối một PR nhỏ. Mỗi PR có test, CI xanh, ảnh trước và sau ở 1366x768 và 1920x1080 từ máy ảo.

1. **Bộ lựa chọn chung cho mọi thanh (khối 2)**, chia nhỏ:
   1. màu, độ trong, màu chữ, viền cho `shelf` và `islands` (điều phối dặn làm trước);
   2. `active_color`, `mark_color`, `indicator` chung;
   3. `radius`, `float`, `height`, `gap` cho mọi thanh;
   4. `position` cho mọi thanh và `style` = `islands` cho thanh trên (đảo trên, đảo dưới).
2. **Mục trên thanh (khối 3):** `clock_place`, `workspaces_place` và chấm không gian làm việc, `right_order`.
3. **Khay và trạng thái (khối 4):** tách viên bên phải, pin, âm lượng %, thông báo. Kèm đặc tả plugin C.
4. **Đồng hồ (khối 5)**, cả hai bản.
5. **Menu Start (khối 7)**, Cinnamon trước; Whisker; đặc tả bảng ứng dụng C.
6. **Cửa sổ (khối 9):** phông monospace có sẵn, nút tiêu đề, rồi khung cửa sổ.
7. **Hình nền (khối 10).**
8. **Nút Start, Control Center, biểu tượng, Tệp, Hôm nay (khối 6, 8, 11).**

Sửa vào `engine.py` (bố cục, `bars()`) và `xfce.py` ở bước 1.4 và 2 dễ đụng việc của agent "giao diện mới". Trước khi
làm hai bước đó sẽ báo điều phối.

---

## 15. Vòng kiểm 3 (16/12)

Đi qua mọi trang của CaramOS Looks như người dùng, trên hai máy ảo: Cinnamon 1.5.4 (kiểu macOS, sáng) và Xfce 1.5.4
(CaramOS cổ điển, xfce4-caramos-plugin 2.10.0). Ở mỗi phần, hỏi: người muốn chỉnh phần này sẽ tìm gì mà chưa có? So với
ảnh Hyprland của chủ dự án (chọn từng đảo, số % pin, tia sét khi sạc) và với macOS, Windows 11, KDE, GNOME.

Ba thứ trong ảnh Hyprland: chọn từng đảo thuộc phần bố cục thanh; số % pin và tia sét đã có (`status`, khối 4.2).

Cột "Tốn": **ít** là vài giờ, chỉ module và engine; **vừa** là thêm kiểu ô mới trong giao diện CaramOS Looks hay chạm
nhiều chỗ; **nhiều** là cần bộ tải về mới hay plugin C.

### 15.1 Lỗi và chỗ hai bản không khớp

| # | Bản | Phần | Thấy gì | Sửa | Tốn |
|---|---|---|---|---|---|
| 1 | Cả hai | Thanh trên | Thanh bên ghi "Bên phải" cho mọi kiểu thanh trên. Đó là giá trị của lựa chọn đầu tiên (vị trí đồng hồ), không phải tên kiểu | Ghi kiểu thanh: "Một dải liền", "Hai đảo", "Một dải nổi" | xong (#168) |
| 2 | Cả hai | Hôm nay | Thanh bên ghi "Thứ Tư" vào mọi ngày. Đó là nhãn mẫu của lựa chọn "Thứ" | Ghi "Có"; tắt ngày âm thì "Không âm lịch" | xong (#168) |
| 3 | Cả hai | Khay và trạng thái | Thanh bên luôn ghi "Như CaramOS", kể cả khi đã đổi số % pin hay biểu tượng | Ghi "Đã chỉnh" khi có lựa chọn khác mặc định | xong (#168) |
| 4 | Xfce | Menu Start | Launchpad và Start kiểu Windows 11 có trong danh sách, chữ phụ nói "toàn màn hình như macOS", "ghim, đề xuất". Trên Xfce cả hai là Whisker xếp lưới | Chữ phụ riêng cho Xfce: "Whisker xếp lưới biểu tượng" | xong (#168) |
| 5 | Cả hai | Thanh trên, Thanh tác vụ | Lựa chọn không dùng cho kiểu đang chọn vẫn hiện như thường, ví dụ "cách mép màn hình", "bo góc" khi Kiểu là "Một dải liền" | Làm mờ lựa chọn đó, kèm chữ phụ "Chỉ dùng cho Hai đảo, Một dải nổi" | vừa (mã chung của các ô; báo điều phối trước) |
| 6 | Xfce | Hôm nay | Trang ẩn dù plugin đã có `today-1` (2.11.0) | Đã làm trong PR riêng: mở trang, ghi `lunar` và `weekday` vào `caramos-today` (id 270) khi khác mặc định | xong (#166; ô trên thanh: #169) |
| 7 | Cả hai | Chọn nhanh | Kiểu Unity xưa (sáng) dùng ảnh "Dải lụa tối". Có thể cố ý (thanh trên tối của Unity) | Giữ; ghi lại để chủ dự án xem khi duyệt 1.6.0 | không |

### 15.2 Còn thiếu: làm được ngoài phần bố cục thanh

Xếp theo thứ tự sẽ làm. Mọi lựa chọn mới đều có giá trị "Như trong cài đặt" hay mặc định giữ y như hôm nay, nên các
kiểu chọn nhanh không đổi.

| # | Bản | Phần | Lựa chọn, giá trị | Máy khác có | Cinnamon / Xfce | Tốn |
|---|---|---|---|---|---|---|
| 1 | Cả hai | Khay và trạng thái | `notify_place` "Thông báo hiện ở": `system`, `top` (góc trên phải), `bottom` (góc dưới phải, trên thanh) | Windows 11 góc dưới phải; macOS góc trên phải; KDE cạnh khay | `org.cinnamon.desktop.notifications bottom-notifications` / `xfce4-notifyd /notify-location` (2 trên phải, 3 dưới phải) | xong (#175) |
| 2 | Cả hai | Cửa sổ | `scrollbars` "Thanh cuộn": `system`, `overlay` (hiện khi cuộn), `always` (luôn hiện) | macOS, GNOME, Windows 11 ("Luôn hiện thanh cuộn") | `org.cinnamon.desktop.interface gtk-overlay-scrollbars` / xsettings `/Gtk/OverlayScrolling` (thử trên máy ảo) | xong (#170) |
| 3 | Cả hai | Hình nền | `desktop_items` "Trên màn hình nền": Thư mục riêng, Thùng rác, Máy tính, Ổ đĩa gắn vào (kiểu `set`) | Windows 11 "Biểu tượng màn hình nền"; GNOME, KDE | `org.nemo.desktop home-icon-visible`, `trash-icon-visible`, `computer-icon-visible`, `volumes-visible` / `xfce4-desktop /desktop-icons/file-icons/show-home`, `show-trash`, `show-filesystem`, `show-removable` | xong (#174) |
| 4 | Cả hai | Con trỏ | `size` thêm `64`, `96` cho người nhìn kém (khối 11 gọi là `accessibility_size`; gộp vào `size`) | GNOME tới 96; Windows 11 thanh trượt 1–15 | bộ nào thiếu cỡ thì Xcursor tự lấy cỡ gần nhất; kiểm từng bộ | xong (#171) |
| 5 | Cả hai | Đồng hồ | `format` thêm `%H:%M  %d/%m/%Y` (giờ và ngày số, như Windows 11) và `%a %d/%m  %H:%M` | Windows 11 giờ và ngày số; macOS bật tắt thứ, ngày | chuỗi strftime như các giá trị cũ; Xfce qua `clock-format` (`clock-1`) | xong (#172) |
| 6 | Cả hai | Hình nền | ô "Màu trơn" trong lưới ảnh: `file` = `color`, kèm `color` | Windows 11, macOS, GNOME, KDE | `picture-options` `none` + `primary-color` / `image-style` 0 + `rgba1` | xong (#176) |
| 7 | Cả hai | Cửa sổ (hay Chọn nhanh) | `accent` "Màu nhấn": Theo kiểu, xanh CaramOS, xanh dương, tím, hồng, xám (cam để dành cho khế) | macOS, Windows 11, GNOME 47, KDE đều để ở trang Giao diện | dùng đúng cơ chế của ô "Màu nhấn" trong Control Center | bỏ (xem dưới) |
| 8 | Cả hai | Đồng hồ | `custom`: chuỗi định dạng tự gõ (đã đề xuất ở khối 5) | KDE, Cinnamon (applet đồng hồ) | cần kiểu ô `text` mới | vừa (mã chung của các ô) |

Ghi chú sau khi làm (16/12):

- Mục 6 "Màu trơn" làm khác dự tính: hình nền lưu `solid:#rrggbb`, CaramOS Looks tạo một ảnh PNG một màu
  (`wallimg.solid`) rồi dùng như ảnh riêng. Như vậy không cần đụng `picture-options` hay `image-style`, và "Làm tối",
  ảnh cho chế độ tối, màu chữ trên màn hình nền đều chạy như với ảnh thường.
- Mục 7 "Màu nhấn": bỏ. Control Center đã có ô "Màu nhấn" làm đúng việc này; thêm vào CaramOS Looks là hai chỗ chỉnh
  cùng một thứ.

### 15.3 Còn thiếu: cần plugin C, bộ tải về mới, hay chủ dự án quyết

| # | Bản | Phần | Lựa chọn | Vì sao chưa làm | Tốn |
|---|---|---|---|---|---|
| 1 | Cả hai | Biểu tượng | `folder_color` (khối 11): màu thư mục cho Papirus, Tela tròn | Biến thể màu là bộ icon riêng, phải thêm vào bộ tải về | nhiều |
| 2 | Cả hai | Sáng hay tối | `auto`: tự tối khi trời tối, theo giờ | macOS, KDE có. Cần một timer chạy nền đổi lớp sáng tối | xong (`autodark.py`) |
| 3 | Cinnamon | Cửa sổ | góc nóng (hot corner): rê chuột vào góc thì mở Launchpad hay xem mọi cửa sổ | macOS, GNOME có; Cinnamon có sẵn (`org.cinnamon hotcorner-layout`). Xfce không có cách sẵn | xong (`hot_corner`, `hot_corner_place`) |
| 4 | Cả hai | Màn hình khoá | ảnh riêng cho màn hình khoá và màn hình đăng nhập | Windows 11, macOS có. cinnamon-screensaver dùng hình nền; ảnh màn hình đăng nhập cần quyền root | Cinnamon: đồng hồ, lời nhắn xong (`lock_clock`, `lock_still`, `lock_message`) |
| 5 | Xfce | Control Center | đổi thứ tự ô | macOS, Windows 11 có. Plugin xếp ô theo thứ tự cố định | nhiều (C) |
| 6 | Cả hai | Hôm nay | `moon` bật tắt hình trăng | Ít người cần; plugin C phải thêm thuộc tính | xong (plugin 2.13.0, `today-2`) |

Ghi chú (16/12): mục 6 xong, "Hình trăng" có ở cả hai bản (Xfce cần plugin có `today-2`). Mục 2 (tự tối theo giờ),
mục 3 (góc nóng, chỉ Cinnamon) và một phần mục 4 (màn hình khoá: dạng giờ, hiện tên, ảnh nền theo hình nền) đã được
chọn làm. Mục 1 (màu thư mục) và mục 5 (thứ tự ô) không làm.

Mục 4, phần làm được (16/12), ở phần Đồng hồ, chỉ Cinnamon (`engine.lock_screen_look`, `apply.set_lock_screen`):
- "Đồng hồ trên màn hình khoá": Như trong cài đặt (mặc định), Như đồng hồ trên thanh (24 hay 12 giờ, có giây hay không,
  ngày dạng "Thứ tư, 16 tháng 12", theo LC_TIME), hay Ẩn. "Đồng hồ đứng yên" (`floating-widgets`). "Lời nhắn trên màn
  hình khoá" (`default-message`, một dòng, tối đa 80 ký tự, để trống là không có; cinnamon-screensaver tự escape).
  Mỗi khoá chỉ ghi khi được chọn, bỏ chọn thì tài khoản lấy lại cài đặt cũ (`follow_setting`).
- Không làm được ở mức tài khoản: ảnh riêng hay làm mờ (cinnamon-screensaver luôn dùng `org.cinnamon.desktop.background`),
  ẩn tên (hộp mở khoá luôn hiện tên thật).
- Xfce: light-locker khoá bằng slick-greeter, cấu hình là của hệ thống (`/etc/lightdm/slick-greeter.conf`,
  `draw-user-backgrounds=false`). Nền màn khoá và màn đăng nhập vẫn là nền CaramOS chung (chủ dự án). Chủ dự án chọn
  (21/12) "In lên hình nền khoá": `look/greeter.py` ghi `show-clock` và `clock-format` của slick-greeter ("Ẩn": tắt,
  "Như đồng hồ trên thanh": giờ và giây của thanh, "Mặc định của máy": bỏ khoá Looks đã ghi) và in lời nhắn lên bản sao
  ảnh nền (`/var/lib/caramos/look/login-message.png`) ở chỗ cinnamon-screensaver đặt nó: giữa phần ba bên trái, dưới đồng
  hồ ở giữa màn hình, Be Vietnam Pro 14 đậm (0,66 lần khi màn thấp dưới 1000 px), màu #CCCCCC, bóng 1 px. Nền tối nửa
  đen như hộp đăng nhập của slick-greeter (ảnh CaramOS sáng, Cinnamon thì làm tối ảnh), và luôn cách hộp đăng nhập và
  các dòng tài khoản khác dưới nó 8 px. Phía root (`engine.py system greeter`, qua pkexec) chỉ nhận năm khoá
  (`show-clock`, `clock-format` trong bốn dạng, `message` tối đa 80 ký tự không có ký tự điều khiển, `width`, `height`),
  không chạy shell, không nhận đường dẫn: ảnh gốc là ảnh slick-greeter.conf đang dùng. CaramOS Looks chỉ hỏi mật khẩu sau
  khi Áp dụng (hay Giữ, Hoàn tác) mà màn đăng nhập chưa có đúng thứ đó; Hủy thì không hỏi lại cho cùng lựa chọn.


Mục 2 làm xong (16/12), ở `look/autodark.py`:

- Nhóm "Sáng hay tối" có thêm "Tự động", kèm hai lựa chọn: "Tối từ" (khi mặt trời lặn, hoặc 17:00–22:00) và "Sáng
  từ" (khi mặt trời mọc, hoặc 05:00–09:00).
- Giờ mặt trời lấy theo toạ độ của múi giờ trong `zone1970.tab`, nên không cần biết máy ở đâu. Không có toạ độ, hay ở
  vùng cực có ngày không lặn, thì dùng 18:00 và 06:00.
- Áp dụng thì CaramOS Looks ghi lựa chọn vào `auto-dark.json` và giờ đổi kế tiếp vào `auto-dark.next`. Nó cũng ghi
  một timer systemd của tài khoản: `OnCalendar=*:0/5`, `AccuracySec=1min`, `Persistent=true`.
- Timer chạy `auto-dark.sh`. Script này chỉ so `date +%s` với `auto-dark.next`, nên Python chỉ chạy khi tới giờ đổi.
- Lúc đăng nhập, extension Cinnamon và `session.py` của Xfce cũng chạy `auto-dark.sh` một lần.
- Lúc đổi, engine giữ khoá của CaramOS Looks mà không chờ (`LOCK_NB`). Đang áp dụng kiểu khác thì lần kiểm sau mới
  đổi.
- Tự đổi bằng ô Tối của Control Center thì giữ tới mốc kế tiếp.
- Chọn Sáng hay Tối, hoặc dùng CaramOS cổ điển, thì xoá timer, file unit và file trạng thái.

Mục 3 làm xong (16/12) trên Cinnamon; trên Xfce từ 21/12 (G5, khi plugin có `hot-corner-1`). Ở phần Cửa sổ có thêm
hai lựa chọn:

- "Góc nóng": Như trong cài đặt, Tắt, Xem mọi cửa sổ, Xem mọi không gian làm việc, Hiện màn hình nền.
- "Ở góc": góc nào trong bốn góc. Lựa chọn này chỉ dùng được khi Góc nóng có việc.

Lựa chọn được ghi vào `org.cinnamon hotcorner-layout` (`engine.hot_corner_look`, `apply.set_hot_corners`): góc đã chọn
chạy việc đó khi đưa chuột vào, ba góc còn lại tắt. Bỏ lựa chọn thì thiết lập riêng của tài khoản quay lại.

Xfce (xfwm4 không có góc nóng): chương trình `caramos-hot-corner` của xfce4-caramos-plugin (`hot-corner-1`, từ 2.20.0)
theo dõi con trỏ và chạy việc khi con trỏ vào đúng điểm ảnh ở góc, một lần cho tới khi con trỏ ra khỏi góc, như
Cinnamon. "Hiện màn hình nền" ẩn mọi cửa sổ hay hiện lại (`_NET_SHOWING_DESKTOP`). "Xem mọi cửa sổ" và "Xem mọi không
gian làm việc" mở xfdashboard ở trang cửa sổ, có các không gian làm việc bên cạnh; xfdashboard chỉ chạy khi góc mở nó.
Looks ghi góc và việc vào `~/.local/share/caramos/look/hot-corner` rồi chạy chương trình (`engine.hot_corner_xfce`,
`xfce.write_hot_corner`); những lần đăng nhập sau `session.py` chạy lại (`xfce.session_start`; khi thanh hỏng hay còn
thay đổi chờ Giữ thì `engine.session` làm việc đó). "Mặc định của máy" và "Tắt" dừng chương trình: Xfce không có góc
nóng riêng để trả lại.

### 15.4 "Không thanh tiêu đề" (`titlebar` = `off`)

Không làm được mà giữ nút cửa sổ:
- Bỏ thanh tiêu đề do trình quản lý cửa sổ vẽ là mất luôn nút thu nhỏ, phóng to, đóng của các cửa sổ đó. Người dùng
  chuột không còn cách đóng hay thu nhỏ, chỉ còn phím (Alt + F4, Super + mũi tên).
- Muffin tính chiều cao thanh từ CSS và phông tiêu đề, nên không hạ về 0 bằng CSS được; xfwm4 cần ảnh thanh tiêu đề cao ít
  nhất vài px.
- Ứng dụng tự vẽ thanh tiêu đề (GTK header bar, libadwaita, Chrome) giữ nguyên nút của chúng, nên màn hình sẽ lẫn hai kiểu.

Hướng giữ được nút: "Ẩn thanh tiêu đề khi phóng to" (xfwm4 có sẵn `/general/titleless_maximize`), kèm ba nút cửa sổ
trên Thanh trên cho cửa sổ đang phóng to, như Unity. Ba nút đó thuộc phần bố cục thanh, nên ghi ở đây để làm sau,
không làm trong vòng này. Lựa chọn `thin` (thấp) đã có ở cả hai bản.

Đã làm (16/12): tùy chọn `max_titleless` của Thanh trên kiểu macOS, "Ẩn thanh tiêu đề khi phóng to cửa sổ", mặc định tắt
ở cả hai bản, chỉ có tác dụng khi Thanh trên hiện tên ứng dụng.
- Cinnamon: phần mở rộng CaramOS Looks bỏ khung (`_MOTIF_WM_HINTS`, như Maximus) của cửa sổ đang phóng to cả hai chiều,
  chỉ với cửa sổ do Muffin vẽ khung; cửa sổ tự vẽ thanh tiêu đề giữ nguyên. Khi cửa sổ thôi phóng to, toàn màn hình, hay
  tùy chọn tắt, khung về lại; danh sách cửa sổ đã bỏ khung nằm trong `~/.config/caramos/look/bare-windows`, nên Cinnamon
  khởi động lại vẫn trả khung được. Applet tên ứng dụng hiện ba nút đóng, thu nhỏ, trả về trước tên; bấm đúp vào tên trả
  cửa sổ về, kéo tên kéo cửa sổ ra như kéo thanh tiêu đề.
- Xfce: `/general/titleless_maximize` của xfwm4 và nút của `caramos-appname` (`buttons=all`, `buttons-when=maximised`,
  `buttons-side=left`), cần plugin có `appname-2`.
- Chỉ bỏ khung trên màn hình có thanh chứa tên ứng dụng: màn hình thứ hai không có Thanh trên thì cửa sổ phóng to ở đó
  giữ khung và nút của nó.
- Đã thử trên VM Cinnamon 1920x1080: Nemo, Firefox, Terminal, xed, cửa sổ mở ra đã phóng to, Super + Lên/Xuống,
  Alt + F10, bấm đúp, kéo, ba nút, bật tắt lại, tải lại phần mở rộng, khởi động lại Cinnamon, phóng to rồi thôi năm lần
  liền. Calculator (libadwaita) giữ thanh của nó. CPU lúc rảnh không đổi (bật và tắt đều khoảng 30–60 tick/60 s). Trên
  VM Xfce (plugin 2.18.0): Thunar, Terminal, ba nút, tắt đi trả lại thiết lập xfwm4.
- Chưa thử: LibreOffice và ONLYOFFICE (VM không cài), màn hình thứ hai (VM có thêm đầu ra thứ hai nhưng không bật
  được nó khi không có trình xem SPICE).
