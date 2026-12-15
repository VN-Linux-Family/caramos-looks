# Đặc tả cho plugin C: tên ứng dụng đang dùng trên thanh trên của Xfce

Kiểu macOS có thanh trên (`topbar/menubar`). Thanh này có tên ứng dụng đang dùng, chữ đậm, cạnh nút Start (lựa chọn
`appname`, `bold`). Trên Cinnamon, CaramOS Looks có applet `caramos-appname@caramos` (`applets/`). Trên Xfce hôm nay
lựa chọn này bị tắt (`docs/building-blocks-gap.md`, mục 12). Chủ dự án đã chọn viết nó trong plugin C, không dùng
`xfce4-windowck-plugin` (mục 13).

Tài liệu này nói plugin cần có gì. Cách báo cho CaramOS Looks qua tệp `features` như
`docs/xfce-plugin-spec-status.md` (mục 1). Bản có plugin này ghi dòng `appname-1`.

## 1. Một plugin mới trong gói

- **Tên:** `caramos-appname`, cạnh `caramos-show-desktop` trong `xfce4-caramos-plugin`.
- **Tệp:** `src/caramos-appname.c`, `caramos-appname.desktop`.
- **Chạy trong thanh tác vụ** (`X-XFCE-Internal=true`), như Control Center bản C. Không có tiến trình riêng, không có
  cửa sổ wrapper.
- **Không chặn vòng lặp chính:**
  - dùng `libwnck-3` (`WnckScreen::active-window-changed`, `WnckWindow::name-changed` của ứng dụng);
  - hoặc `libxfce4windowing` nếu bản Xfce của Ubuntu 24.04 có. Xfce 4.18 chưa có, nên dùng `libwnck-3`.
- Gói thêm phụ thuộc dựng `libwnck-3-dev`.

## 2. Chữ hiện ra

Giống applet Cinnamon:
- **Có cửa sổ đang dùng:** tên ứng dụng của nó.
  - Lấy tên từ tệp `.desktop` của ứng dụng: so `WM_CLASS` và `StartupWMClass`, rồi tên tệp, qua `GDesktopAppInfo`.
  - Không tìm được thì dùng `wnck_application_get_name`.
  - Không dùng tiêu đề cửa sổ: tiêu đề đổi theo tài liệu đang mở.
- **Màn hình nền, hoặc không có cửa sổ nào:** "Màn hình nền" (tiếng Anh: "Desktop"). Chữ qua gettext, domain
  `caramos-control-center`.
- **Tên dài:** cắt ở 32 ký tự bằng dấu "…" (`gtk_label_set_max_width_chars`, `PANGO_ELLIPSIZE_END`).
- **Khi trỏ chuột:** không có chữ, như applet Cinnamon.

Đổi tên ngay khi đổi cửa sổ. Không hỏi định kỳ.

## 3. Thuộc tính

Thuộc tính xfconf của plugin, `/plugins/plugin-<id>/<tên>`, nối bằng `xfconf_g_property_bind`:

| Thuộc tính | Kiểu | Mặc định | Ý nghĩa |
|---|---|---|---|
| `bold` | bool | `true` | chữ đậm (thêm lớp `caramos-appname-bold`) |

Màu chữ và phông do CSS của CaramOS Looks quyết định:
- tên widget `caramos-appname`;
- nhãn bên trong là `label`.

Plugin không tô gì trong `data/style.css`.

## 4. Bấm vào

Bấm vào tên mở menu của plugin, giống chuột phải. Không làm gì thêm: Xfce không có menu ứng dụng chung như macOS.

## 5. Test

Thêm vào `tests/` của gói:

**Hàm thuần.** Một hàm nhận `WM_CLASS`, tên của wnck và danh sách tệp `.desktop` giả (thư mục `XDG_DATA_DIRS` tạm),
trả về chữ hiện ra. Test với:
- Firefox (`StartupWMClass`);
- Tệp (Thunar, trùng tên tệp);
- một cửa sổ không có `.desktop`;
- màn hình nền;
- tên dài 40 ký tự.

**Dưới `xvfb`.** Mở hai cửa sổ GTK có `WM_CLASS` khác nhau, đổi qua lại, kiểm chữ đổi theo.

## 6. Thử trên máy ảo

Thử trên bản Xfce mới nhất, ở 1366x768 và 1920x1080:
- CaramOS Looks bật kiểu macOS có thanh trên.
- Mở Tệp, Firefox, Máy tính. Đổi qua lại, chụp thanh trên mỗi lần.
- Bấm vào màn hình nền: chữ là "Màn hình nền".
- `bold = false`: chữ thường.

## 7. Việc của CaramOS Looks sau khi plugin có `appname-1`

- `xfce_layout` đặt plugin `caramos-appname` cạnh nút Start trên thanh trên, khi `menubar.appname` bật. Id riêng như
  `XFCE_TASKLIST`.
- Ghi `bold` theo `menubar.bold`.
- CSS Xfce của menubar tô `#caramos-appname label` bằng màu chữ của thanh trên (`fg`).
- Bỏ `appname` và `bold` khỏi danh sách tắt trên Xfce. Chưa có `appname-1` thì vẫn tắt.
