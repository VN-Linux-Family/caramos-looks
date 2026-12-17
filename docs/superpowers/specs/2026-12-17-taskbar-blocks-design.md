# Thanh tác vụ theo 3 khối

Ngày 17/12. Chủ dự án đã duyệt hướng làm, theo sơ đồ "Thanh tác vụ mới: 3 khối, chỉnh giống nhau".

## Vì sao

Chủ dự án (17/12): "đừng chọn kiểu kệ nữa tất cả là module mà… mỗi cái là 1 cục riêng, mỗi cái cài như nhau thôi…
hiện tại tôi chọn kệ caramos nó lại tắt 1 số thứ đi, tôi chọn 3 đảo nó lại tắt 1 số thứ đi… bạn đang rất rời rạc
không đồng nhất khiến tôi rất khó dùng".

Trang Thanh tác vụ hôm nay có 5 module "kiểu": `bar`, `dock`, `islands`, `shelf`, `unity`. Mỗi kiểu có một bộ lựa chọn
riêng. Đã đối chiếu `main` ở 3c6e740:

- **Đổi kiểu là mất hết thứ đã chỉnh.** `_pick_module` ghi `{"use": mid}` (customize.py).
- **Có thứ mất đi mà không báo.**
  - "Hôm nay" chỉ nằm trong bố cục của `bar`. Trang Ngày giờ vẫn ghi "Có".
  - Hiện màn hình nền chỉ có ở `bar` và `islands`.
  - Thùng rác chỉ có ở `dock` và `unity`.
  - Không gian làm việc không có ở `dock` và `unity`.
- **Cùng một ý, mỗi kiểu một khác.**
  - Độ trong suốt mặc định là 6, 52/64, 18/14, 18/22 hoặc 18.
  - Bo góc: có ở kiểu này, không có ở kiểu kia, và bị tắt ở Kệ "3 đảo".
  - Màu nền mang 4 tên: Màu nền, Màu kính, Màu đảo, Màu thanh.
  - Khoảng cỡ icon cũng khác: 16–48, 40–80, 24–40, 24–32, 32–64.

## Mục tiêu

- Thanh có 3 khối: **Start**, **Ứng dụng** và **Khay**.
  - Khay gồm khay icon, trạng thái (Wi-Fi, âm lượng, pin), Control Center, đồng hồ, thông báo, máy in và trợ giúp.
- Khối nào cũng có cùng một bộ chỉnh, cùng tên, cùng khoảng giá trị.
- Khối nào đặc biệt thì có thêm lựa chọn riêng.
- Mọi thứ đang có ở bất kỳ kiểu nào đều dùng được ở mọi cách bày: Hôm nay, Hiện màn hình nền, Thùng rác, Không gian
  làm việc, tên cửa sổ.
- Năm kiểu cũ thành **Chọn nhanh**. Bấm vào chỉ điền sẵn giá trị cho cả thanh và 3 khối. Sau đó chỉnh tiếp thoải mái.
  Không lựa chọn nào bị khóa hay tắt vì đã chọn một kiểu.
- Một lựa chọn không làm được trong tình huống hiện tại (ví dụ trên Xfce) thì hiện mờ, kèm một dòng lý do. Không ẩn
  lựa chọn đó, và không để nó im lặng không làm gì.

## Không làm

- Không đổi Thanh trên (`topbar`) ở đợt này. Thanh trên vẫn nhận Start và Khay như hôm nay, theo cả khối (mục 4).
  Thanh trên làm theo khối ở đợt sau, khi đợt này đã chạy ổn.
- Không thêm khối thứ tư. Đồng hồ ở giữa vẫn là một lựa chọn của khối Khay, như hôm nay.
- Không đổi Start menu, Control Center, Lịch: đó là trang riêng.

## Điều không được để xảy ra

- Một tệp `.caramos-look` cũ mở ra mà thanh khác hẳn trước.
- Một preset khi áp dụng mà mất thứ nó từng có, chẳng hạn khay của Dock hay nút hiện màn hình nền của Đảo.
- Trên Xfce, một lựa chọn hiện ra mà không làm gì.

## Cách làm đã chọn

**Mỗi khối là một vùng của panel.** Cinnamon cho mỗi cạnh màn hình một panel, mỗi panel có ba vùng
(`#panelLeft`, `#panelCenter`, `#panelRight`). Mỗi vùng có kiểu CSS riêng và cỡ icon riêng
(`panel-zone-icon-sizes`). Đảo CaramOS hôm nay đã vẽ từng vùng thành một đảo. Cách mới tổng quát hóa cách đó: một
khuôn CSS chung vẽ một khối theo các lựa chọn của nó.

Trên Xfce, "Tách rời" cho mỗi khối một panel riêng, như kiểu `islands` hôm nay (`xfce_layout`, mỗi vùng một panel).
"Liền một thanh" là một panel dài, như `bar`.

Hai cách đã loại:
- **Mỗi khối một panel Cinnamon.** Cinnamon chỉ có một panel ở mỗi cạnh.
- **Giữ 5 kiểu, chỉ đồng bộ tên lựa chọn.** Vẫn còn khái niệm "kiểu", đúng cái chủ dự án không muốn. Các khoản bị mất
  vẫn còn.

## Thiết kế

### 1. Dữ liệu

Thêm một module taskbar mới, `blocks`. Từ nay `use` của taskbar luôn là `blocks`. Module cũ còn trong repo để đọc look
cũ (mục 6), nhưng trang không còn hiện chúng như những lựa chọn.

Lựa chọn của `blocks`. Khóa phẳng, có tiền tố khối, để `when`, `advanced` và `xfce` dùng được như mọi module khác.

**Cả thanh:**

| Khóa | Nhãn | Giá trị | Mặc định |
|---|---|---|---|
| `position` | Vị trí | `bottom` Dưới, `top` Trên, `left` Trái | `bottom` |
| `joined` | Các khối | `true` Liền một thanh, `false` Tách rời | `false` |
| `bar_color` | Màu thanh (khi Liền) | màu, có `auto` | `auto` |
| `bar_transparency` | Trong suốt của thanh (khi Liền) | 0–100 % | 18 |
| `bar_radius` | Bo góc thanh (khi Liền) | 0–32 | 0 |
| `float` | Cách mép màn hình | 0–24 | 0 |
| `autohide` | Tự ẩn (Nâng cao) | như hôm nay: `false`, `true`, `intel` | `false` |

**Mỗi khối.** `X` là `start`, `apps` hoặc `tray`. Cùng khóa, cùng nhãn, cùng khoảng giá trị:

| Khóa | Nhãn | Giá trị |
|---|---|---|
| `X_place` | Chỗ trên thanh | `left` Trái, `center` Giữa, `right` Phải |
| `X_color` | Màu nền | màu, có `auto` (theo giao diện) |
| `X_transparency` | Trong suốt | 0–100 % |
| `X_radius` | Bo góc | 0–32, có `pill` (tròn hẳn) |
| `X_icon` | Cỡ icon | 16–80 |
| `X_border` | Viền (Nâng cao) | `auto`, `none`, `hairline`, `accent`, `custom` |
| `X_border_color` | Màu viền (Nâng cao, khi `custom`) | màu |

`X_color` có thêm giá trị `none` (Không nền): khối không vẽ nền của riêng nó. Khi `joined` là `true`, thanh vẽ một nền
chung, rồi khối nào có nền thì vẽ nền của nó lên trên. Đó là cách "Kệ liền" hôm nay vẽ: một thanh, và các viên nằm
trên thanh. Dock là `joined=false`: khối Ứng dụng có nền kính, còn Start và Khay là `none`.

**Lựa chọn riêng của từng khối:**
- **Start:** `start_button`, kiểu nút (giữ các giá trị của trang Nút Start hôm nay; trang đó vẫn là nơi chỉnh chi
  tiết).
- **Ứng dụng:**
  - `apps_indicator`: dấu app đang mở, `pill`, `dot`, `arrow`, `none`.
  - `apps_labels`: hiện tên cửa sổ.
  - `apps_trash`: thùng rác ở cuối.
  - `workspaces`: không gian làm việc, `none`, `after-start` (ngay sau Start) hoặc `before-tray` (ngay trước Khay),
    đúng như `workspaces_place` `left`/`right` hôm nay; kèm `workspaces_style`, `dots` hoặc `numbers`. Thuộc khối Ứng
    dụng trên trang.
  - `apps_gap` (Nâng cao): khoảng cách giữa icon.
  - `apps_tile` (Nâng cao): ô nền sau icon, của Unity.
  - `apps_active_color`, `apps_mark_color` (Nâng cao).
  - `tasks` (Nâng cao): như hôm nay.
- **Khay:**
  - `tray_split`: tách viên, giữ giá trị `one`, `groups`, `each` của `right_split`.
  - `tray_order`: thứ tự, `right_order` hôm nay (Nâng cao).
  - `tray_clock`: đồng hồ, `here` ở trong khay hoặc `center` ở giữa thanh, thay `clock_place`.
  - Hôm nay: một công tắc trong khối Khay, ghi vào đúng slot `today` mà trang Ngày giờ dùng. Như vậy hai trang chỉ có
    một thiết lập. Hôm nay có thêm `today_place`: `tray` ở trong Khay hoặc `left` ở đầu trái thanh. Mặc định `left`,
    như Dải liền hôm nay.
  - `tray_show_desktop`: Hiện màn hình nền.
  - `% pin` và sấm khi sạc nằm ở trang Trạng thái. Khay chỉ dẫn sang đó, không lặp lại.

`glass` (`none`, `soft`, `strong`) thành một lựa chọn của mỗi khối, `X_glass`, Nâng cao. Trên Xfce nó hiện mờ với lý
do "Xfce chưa làm được kính mờ".

**Cả thanh, Nâng cao:** `fg` (Màu chữ, như Đảo/Kệ hôm nay, `start_bar_dark()` đọc nó) và `pad` (Khoảng cách tới
biểu tượng, của Dải liền).

**Look cũ đổi sang khối (`blocks_from_style`):**
- `shelf` với style `shelf` cho `joined=true`, và `pill_color` thành `apps_color`.
- `shelf` với style `islands`, và `islands`, cho `joined=false`.
- `start_place=apps` cho Start chung chỗ với Ứng dụng, đứng trước. `start_place=right` cho Start vào chỗ Phải. Start
  khi đó đứng trước Khay, chứ không đứng sau cùng như hôm nay. Đây là một khác biệt được chấp nhận.
- Unity: thùng rác hôm nay nằm ở vùng phải với khay. Từ nay nó nằm cuối khối Ứng dụng. Đây là khác biệt được chấp nhận
  thứ hai.
- Chọn nhanh "Kệ" điền style Kệ liền, "Đảo" điền ba đảo.

### 2. Bày các khối

`bars()` dựng lại từ các khối:
1. Mỗi khối vào vùng `X_place` của panel ở `position`.
2. Hai khối cùng một vùng thì nằm cạnh nhau, theo thứ tự Start, Ứng dụng, Khay. Trên Cinnamon một vùng là một actor,
   nên hai khối chung vùng vẽ thành một đảo. Lựa chọn màu, trong suốt và bo góc của vùng đó lấy theo khối đứng
   trước. Trang ghi một dòng dưới "Chỗ trên thanh": "Start và Ứng dụng đang chung một chỗ nên dùng chung nền".
3. `tray_clock == "center"` đặt đồng hồ một mình ở vùng giữa. Khối đang ở giữa (nếu có) dời sang trái, như hôm nay.
4. Các mục lấy từ `ITEMS` như cũ. "Hôm nay", "Hiện màn hình nền", "Thùng rác" và "Không gian làm việc" luôn có chỗ, vì
   chúng thuộc một khối chứ không thuộc một kiểu.

Kết quả của `bars()` giữ nguyên dạng hôm nay: `(side, module, options, {"left", "center", "right"})`. Vì vậy `layout()`,
`xfce_layout()`, `compose()` và Thanh trên vẫn dùng được.

### 3. Vẽ (Cinnamon)

- `look/modules/taskbar/blocks/style.css`: một khuôn cho một khối. Khuôn này được render ba lần, một lần cho mỗi vùng
  có khối, với biến của khối đó.
- Phần vẽ thanh liền chạy khi `joined` là `true`.
- `panel.height`: icon lớn nhất trong các khối, cộng phần đệm, cộng `float`.
- `panel.zones`: cỡ icon từng vùng theo khối của vùng đó. Cỡ khay ở vùng có khối Khay vẫn cố định 18/16 như sửa ngày
  17/12 (#227): `tray_icon` chỉ đổi icon khay khi lớn hơn 18.
- Kính mờ, dải nổi (`strip`) và các mốc `CENTER_CLOCK`, `RIGHT_EMPTY` lấy từ các module cũ. Mỗi thứ chạy theo khối,
  không theo kiểu.

### 4. Thanh trên

`start_here` và `tray_here` của Thanh trên nay dời **cả khối**:
- Khối được dời ra khỏi thanh dưới với mọi mục của nó, trừ Hiện màn hình nền (ở lại cuối thanh dưới, như hôm nay).
- Màu, bo góc và cỡ icon của khối không áp dụng ở Thanh trên trong đợt này. Các lựa chọn đó hiện mờ, kèm dòng "Đang ở
  Thanh trên: chỉnh ở trang Thanh trên".
- Trang Thanh tác vụ vẫn hiện khối đó, với dòng "Đang ở Thanh trên", và nút "Đưa về thanh dưới" (tắt `start_here` hoặc
  `tray_here`).
- Trang không ẩn khối đó và không để các lựa chọn của nó im lặng.

### 5. Trang Thanh tác vụ

```
Chọn nhanh:  [Dải liền] [Dock] [Đảo] [Kệ] [Unity]     ← tile như hôm nay, bấm là điền giá trị
Cả thanh     Vị trí · Các khối (Liền / Tách rời) · Cách mép · (Liền: Màu, Trong suốt, Bo góc) · Nâng cao: Tự ẩn
▸ Start      Chỗ · Màu nền · Trong suốt · Bo góc · Cỡ icon · Kiểu nút · Nâng cao
▸ Ứng dụng   Chỗ · Màu nền · Trong suốt · Bo góc · Cỡ icon · Dấu app đang mở · Tên cửa sổ · Thùng rác
             · Không gian làm việc · Nâng cao
▸ Khay       Chỗ · Màu nền · Trong suốt · Bo góc · Cỡ icon · Tách viên · Đồng hồ · Hôm nay · Hiện màn hình nền
             · Nâng cao
```

- Ba khối là `Adw.ExpanderRow`. Lần đầu mở trang thì ba khối đều đóng. Sau đó trang nhớ khối nào đang mở (#226).
- Tile Chọn nhanh đang có viền xanh khi giá trị khớp hẳn một kiểu. Chỉnh khác đi thì không tile nào sáng. Phụ đề trên
  thanh bên ghi "Tùy chỉnh".
- Bấm Chọn nhanh sau khi đã chỉnh thì hỏi lại trước khi ghi đè: "Thay các chỉnh của bạn bằng kiểu Dock?" với hai nút
  Thay và Giữ.

### 6. Look cũ và preset

- `engine.read_look_json` và `resolve`: `taskbar.use` khác `blocks` được đổi sang `blocks` qua `blocks_from_style(use,
  options)`.
  - Mỗi kiểu có một bảng đổi, ví dụ: `dock` cho `apps_place=center`, `start_place=left` theo `start_place` cũ,
    `apps_icon=icon`, `apps_radius=radius`.
  - Lựa chọn cũ nào không có chỗ thì giữ giá trị mặc định của kiểu đó.
- Preset ghi lại theo `blocks`, sinh bằng `blocks_from_style` rồi ghi vào `look/presets/*.json`.
- Test mới: mọi preset, và vài `.caramos-look` mẫu (người làm tự viết vào `tests/data/looks/`, mỗi kiểu cũ ít nhất một
  tệp có chỉnh khác mặc định), cho cùng **bố cục** (`bars()`: vùng và mục) như ở 3c6e740. Chỉ được khác ở hai chỗ đã
  chấp nhận ở mục 1 (Start ở chỗ Phải, thùng rác của Unity). Test ghi rõ hai chỗ đó.
- CSS được phép khác. Mỗi PR đổi CSS kèm ảnh trước và sau của mọi preset, sáng và tối, ở 1920x1080 trên máy ảo.
  Quyết định của người viết: không giữ CSS giống từng byte, vì mục đích là một khuôn chung. Bù lại, ảnh trước/sau của
  từng preset được chủ dự án duyệt.

### 7. Xfce

- `joined=false`: mỗi khối một panel. Đó là `xfce.panel = "islands"` hôm nay, với màu và trong suốt theo khối.
- `joined=true`: một panel dài (`bar`).
- Bo góc mỗi khối làm bằng CSS của theme Looks, như đảo hôm nay.
- Người làm tự dò những gì Xfce không làm được (kính mờ đã biết; `start_place` hôm nay là `xfce: false`, nhưng mỗi khối
  một panel nên chỗ Trái/Giữa/Phải có thể làm được), thử trên máy ảo rồi mới đánh dấu.
- Không làm được trên Xfce thì đánh dấu `"xfce": false` và **hiện mờ kèm lý do**, không ẩn. Đây là quy tắc mới, áp
  dụng cho cả trang này. Hôm nay các lựa chọn đó bị ẩn.
- Cỡ khay đi theo `tray` của panel, như #229.

## Chia PR (mỗi PR một việc, theo thứ tự)

1. `blocks` trong engine: module, `bars()` theo khối, `blocks_from_style`, đọc look cũ. Test bố cục của mọi preset.
   Chưa đổi trang.
2. Khuôn CSS khối cho Cinnamon, và preset chuyển sang `blocks`. Kèm ảnh trước/sau từng preset.
3. Trang Thanh tác vụ mới: Chọn nhanh, Cả thanh, 3 khối, dòng lý do khi hiện mờ, hỏi trước khi ghi đè.
4. Xfce: panel theo khối, quy tắc "mờ kèm lý do".
5. Thanh trên dời cả khối, kèm "Đưa về thanh dưới".

Mỗi PR: test xanh, thử trên máy ảo Cinnamon và Xfce, ảnh trong PR. Sau mỗi merge thì sync #131.

## Để người làm tự quyết

- Tên biến trong khuôn CSS, và cách render ba lần.
- Bảng đổi chi tiết của `blocks_from_style` cho từng lựa chọn cũ, miễn đúng test bố cục.
- Phần đệm trong công thức chiều cao.
- Câu chữ tiếng Việt của các dòng lý do: viết kiểu nói thường, không viết "máy này".
