# Kiểm giao diện CaramOS Looks (QA)

Cách kiểm một thay đổi của CaramOS Looks trước khi báo xong. Tiêu chí ở `docs/acceptance.md`, giá trị ở
`docs/design-system.md`. Phương pháp theo skill design-review (OneRedOak/claude-code-workflows): xem trên màn hình thật
trước, mọi trạng thái, mọi lỗi có ảnh làm chứng, xếp loại lỗi.

## 1. Chuẩn bị

Hai máy ảo libvirt cài CaramOS bản mới nhất, đã đăng nhập:

- một máy Cinnamon, một máy Xfce;
- trên máy Xfce: `dpkg-query -W xfce4-caramos-plugin` phải là bản mà CaramOS sắp phát hành mang theo (1.6.0: 2.20.0).
  Plugin cũ hơn làm menu Start thành Whisker, không phải thứ người dùng nhận;
- cùng độ phân giải trên hai máy khi so (1280x800, rồi 1920x1080: `xrandr -s 1920x1080` trong phiên);
- người kiểm cần hai lệnh: một lệnh chạy một script trong máy ảo (ví dụ `vm-dev.sh run` của CaramOS), và quyền
  `virsh` với máy ảo đó (ảnh màn hình, chuột và bàn phím ảo).

Dựng và đưa bản cần kiểm vào máy ảo:

```bash
make build                       # dist/look
make test                        # test đọc dist/look
# chép dist/look vào ~/deb-push trong máy ảo (rsync), rồi tools/qa/vm/apply.sh đặt nó vào chỗ khi áp kiểu đầu tiên
```

Ghi lại bản đang chạy trong máy ảo (commit, ngày dựng). Kiểm bản cũ thì không tính.

## 2. Thanh: chạy tự động

```bash
export QA_RUN="vm-dev.sh run"          # lệnh chạy một script trong máy ảo (của máy Cinnamon)
export QA_DOMAIN=caram1.5.4n           # tên máy ảo libvirt
tools/qa/run.sh qa cinnamon caramos caramos-dark win-light win-dark mac-light mac-dark \
    hypr-light hypr-dark unity-light unity-dark caramos-classic
# rồi làm lại với QA_RUN, QA_DOMAIN của máy Xfce, tên bản "xfce", và QA_RESTART=1 (dưới đây)
tools/qa/report.py qa                  # FAIL theo B1-B7 và P1, WARN; qa/<kiểu>/report.md, qa/<kiểu>/sheet.png
```

Chạy khi máy chủ rảnh: đừng chạy `make test` hay dựng gói cùng lúc. Máy chủ bận thì ảnh chụp đến muộn hơn 0,5 giây,
chú thích (tooltip) đã hiện và che ô sáng (thấy 20/12: một ô của ứng dụng đo ra rộng 133 px, màu xám tối).

`run.sh` trước hết giữ cho bút cảm ứng ảo (USB tablet) của máy ảo luôn thức (`tools/qa/vm/awake.sh`): khi nó ngủ (USB
autosuspend), máy ảo bỏ mọi sự kiện chuột từ máy chủ mà không báo gì, không thứ nào sáng lên, mọi ô đều "không đo được".

Trên Xfce, chạy với `QA_RESTART=1` khi bản dựng mới đổi phần `gtk.css` của một module. xfce4-panel chỉ đọc
`~/.config/gtk-3.0/gtk.css` lúc khởi động. `run.sh` khởi động lại panel một lần, sau kiểu đầu tiên
(`tools/qa/vm/panel.sh`), như lúc người dùng đăng nhập lại sau khi cập nhật. Các kiểu sau thì đổi khi panel đang
chạy, như người dùng đổi kiểu, nên vẫn thấy lỗi màu không đổi theo chế độ (B17). Thứ tự nên là một kiểu sáng rồi đúng
kiểu đó ở chế độ tối.

`run.sh` làm với mỗi kiểu:

1. Áp kiểu trong máy ảo (`tools/qa/vm/apply.sh`), chờ thanh dựng lại.
2. Đọc các thanh (`tools/qa/vm/bars.sh`): cạnh nào, dày bao nhiêu.
3. Đưa chuột ra giữa màn hình, chụp màn hình lúc nghỉ (`virsh screenshot`: đúng thứ màn hình hiện, có cả hiệu ứng).
4. Tìm mọi thứ vẽ trên mỗi thanh (`tools/qa/measure.py items`).
5. Đưa chuột ra giữa màn hình, rồi trỏ vào từng thứ bằng chuột ảo của máy ảo (QMP `input-send-event`), chụp sau
   0,3 giây (`vshot.py`), đo ô sáng
   (`tools/qa/measure.py patch`): khung ô sáng, cao, rộng, khoảng tới hai mép thanh, bo góc, màu, và khung của
   nội dung bên trong với padding bốn phía.
6. Bấm Super, chụp menu Start, bấm Esc.

`measure.py` chỉ đọc ảnh, nên số đo của hai bản so được với nhau. Nó đo ô sáng là vùng điểm ảnh đổi màu giữa ảnh lúc
nghỉ và ảnh lúc trỏ chuột; nội dung là điểm ảnh trong ô sáng khác hẳn màu của ô. Điểm ảnh ở bốn góc, ngoài hình bo
của ô, và viền khử răng cưa của chính ô sáng không tính là nội dung: ở chế độ tối, thanh ở đó khác hẳn màu ô sáng
(trước đây một viên tròn đo ra padding phải 1 px). Sửa `measure.py` thì đo lại ảnh đã chụp, không cần máy ảo:
`tools/qa/remeasure.py OUT [kiểu ...]`. Lưu ý:

- Đồng hồ đổi phút giữa hai ảnh thì vùng chữ đồng hồ cũng đổi: số đo ô sáng của đồng hồ vẫn đúng, nhưng chạy lại
  nếu báo cáo lạ.
- Icon âm lượng có sóng nhạt hơn ngưỡng nội dung: viên mạng và âm lượng đo ra lệch 3 px (ví dụ 12 px trái, 15
  phải) ở cả hai bản. Không phải lỗi khi hai bản cùng lệch như nhau. Icon có hình lệch (một icon khay hình lá)
  cũng vậy.
- Chữ giờ đổi theo phút: chữ số 1 hẹp hơn các số khác, nên padding của viên giờ lệch 1 đến 2 px tuỳ giờ.
- Ô sáng nào trong suốt quá (màu chỉ khác nền dưới 6 trên 255) thì `measure.py` không thấy. Khi một thứ "không có
  ô sáng" trong báo cáo, mở ảnh `h-*.png` xem bằng mắt trước khi kết luận. Ví dụ: các viên của kiểu CaramOS chỉ
  tối đi khoảng 10 trên 255 khi trỏ chuột.
- Chú thích (tooltip) hiện ra sau 0,5 giây, và trên Xfce nó che một phần thanh. Vì thế `run.sh` chụp bằng
  `vshot.py`, 0,3 giây sau khi trỏ (`virsh screenshot` mất 0,8 giây, đủ để chú thích hiện), và đưa chuột ra khỏi
  thanh trước mỗi lần trỏ (vừa có chú thích thì GTK hiện chú thích tiếp theo ngay). Máy chủ bận (20/12: phần mềm
  diệt virus chiếm hết một nhân) vẫn làm ảnh chậm quá 0,5 giây, nên `vshot.py` so ảnh với `rest.png` ở 3 hàng (cột)
  đầu của thanh phía giữa màn hình, nơi ô sáng không chạm tới: có chú thích đè lên thanh thì chụp lại, tối đa 4 lần,
  giữ ảnh sạch nhất. Một ô sáng rộng hàng trăm điểm ảnh trong báo cáo vẫn có thể là chú thích: mở ảnh `h-*.png`.

`report.py` in lỗi của từng bản trước (dòng `cinnamon:` và `xfce:`, tiêu chí B), rồi lỗi khác nhau giữa hai bản
(P1). Đọc dòng `cinnamon:` trước: Cinnamon chỉ là mẫu khi chính nó đạt (P0). Cách nó xếp các ô sáng:

- Tấm sau icon ứng dụng: ô gần vuông quanh một icon to từ 18 px, ở ba phần năm giữa thanh, cùng các ô cùng cỡ với
  nó. Nhóm này được thấp hơn ô của khay (B1), nhưng vẫn phải nằm giữa thanh (B2).
- Chấm không gian làm việc (ô sáng nhỏ hơn 20 px, không có nội dung riêng): không xét B1-B7, xem bằng mắt (B20).
- Thanh nổi của Cinnamon (đảo tách rời, "Cách mép màn hình" lớn hơn 0): panel giữ cả khoảng trống phía mép màn
  hình và lề trong của đảo, nên B2 tính trong phần thanh nhìn thấy (`band()`, đọc từ tệp kiểu).

Để ghép ô sáng của hai bản, `report.py` chia mỗi thanh làm ba phần: một phần ba đầu, khúc giữa, một phần ba cuối.
Trước hết nó ghép hai ô cùng chỗ (chung ít nhất 60 % bề ngang của ô ngắn hơn): một ô không đo được ở một bản thì
không đẩy các ô khác đi. Các ô còn lại ở phần đầu ghép theo thứ tự tính từ đầu thanh, ở phần cuối theo thứ tự tính
từ cuối thanh. Ô sáng ở khúc giữa ghép với ô gần nhất trong 40 px. Làm vậy thì khay có thêm một icon trên một máy
chỉ đẩy các ô khác đi, không làm ghép sai.

Mỗi cặp so: cao, padding, bo góc, màu, và chỗ trên màn hình. Mép trên và mép dưới so bằng toạ độ màn hình, vì panel
của hai bản không nhất thiết dày bằng nhau. Rộng và chỗ bắt đầu dọc theo thanh (±2 px) chỉ so khi nội dung bằng
nhau (±2 px): chữ tiếng Việt trên máy này, tiếng Anh trên máy kia thì chỉ so padding.

Thứ không sáng lên khi trỏ chuột thì `report.py` không ghép được: icon trên Dock của kiểu macOS (không có ô sáng,
như macOS), ô của thanh dọc lúc nghỉ, icon khay lúc nghỉ. So chỗ của chúng bằng `tools/qa/shift.py`: nó tìm mỗi
hình của ảnh Cinnamon trên ảnh Xfce và in độ lệch.

```bash
# Dock ở 1280x800: hàng 726-788, giữa từng icon trên ảnh Cinnamon (đọc từ rest.png hay từ cây actor của Cinnamon)
tools/qa/shift.py qa/mac-light/cinnamon/rest.png qa/mac-light/xfce/rest.png h 726 788 288 364 440 516 592 668 744 820 896 993
```

Mỗi dòng: chỗ trên ảnh Cinnamon, độ lệch dọc theo thanh (dương là sang phải trên Xfce), độ lệch ngang qua thanh, sai
khác còn lại. Sai khác trên 10 là hai bản vẽ khác hình ở đó (icon khác, chú thích): độ lệch khi ấy không có nghĩa.
B25 đòi mọi icon lệch không quá 1 px.

- Dòng FAIL: khác sai số. Một chỗ đã ghi ở `docs/system-design.md` mục 5 vẫn là FAIL: ghi mã việc của nó (G1...),
  đừng bỏ qua (`docs/acceptance.md`, P4).
- Dòng WARN: ô sáng chỉ có ở một bản. Nhìn ảnh lúc nghỉ của hai bản: nếu đó là icon của một ứng dụng chỉ chạy trên
  một máy (ví dụ icon cập nhật), ghi vào báo cáo là khác môi trường. Nếu là một thứ của kiểu bị thiếu, đó là lỗi.
- `sheet.png`: mỗi hàng một cặp ô sáng phóng 3 lần, Cinnamon bên trái, Xfce bên phải.

## 3. Phần kiểm bằng mắt

Với mỗi kiểu, sáng và tối, ở hai bản:

0. **Cinnamon trước (P0).** Soát Cinnamon với mọi tiêu chí dưới đây trước khi so với Xfce. Ghi lỗi của Cinnamon
   riêng.
1. **Trạng thái mở (B12).** Bấm nút Control Center, đồng hồ, Hôm nay, nút Start: chụp; ô sáng lúc mở giữ hình của
   lúc hover. Bấm Esc. Bấm một thứ bên phải rồi một thứ bên trái, xem các ứng dụng giữa thanh còn sáng rõ (B13).
   Đường kẻ của thanh (B16): lấy màu một điểm của đường kẻ, ngoài các ô sáng, ở hai bản, sáng và tối. Đổi sáng sang
   tối khi panel đang chạy: không màu nào còn của chế độ trước (B17).
2. **Khay (B7, B9, B18), không gian làm việc (B20).** Viên ngày của kiểu CaramOS: chờ đồng hồ đổi phút rồi mới chụp;
   phần âm lịch phải nhạt hơn ngày dương (B18). Kiểu có chấm không gian làm việc (Hyprland): cắt đảo chứa chấm ở
   hai bản, so cỡ chấm, khoảng cách, màu chấm đang dùng. Cắt góc phải phóng 3 lần. Đo khoảng giữa các icon và chữ (từ mép phải của thứ này tới mép trái
   của thứ kia). Gọi tên từng icon.
3. **Chữ (B10).** Phông và độ đậm: Cinnamon `gsettings get org.cinnamon.desktop.interface font-name`, Xfce
   `xfconf-query -c xsettings -p /Gtk/FontName`; nhìn ảnh cắt: Hôm nay, đồng hồ, phần trăm pin cùng nét thường.
4. **Tương phản (B11).** Thanh trong suốt: đổi sang một hình nền sáng và một hình nền tối, cắt góc phải, đo màu chữ
   và màu nền ngay sau nó, tính tỉ lệ tương phản.
5. **Menu Start (M1-M8).** Ảnh `menu.png` của hai bản đặt cạnh nhau; trỏ vào một ứng dụng trong menu, cắt ô sáng.
   Xem phía sau menu có hình gì hiện ra không (M7): mở menu khi có icon trên màn hình nền và một cửa sổ phía sau
   (Tệp tin ở giữa màn hình). Kiểu CaramOS: lấy ảnh mờ về (`glass-*.jpg` trong `~/.config/caramos/look/build/wall`,
   hay `blur/<tên>`), phóng như "Phóng to", trộn màu bảng theo "Độ trong suốt" rồi so với vài điểm trong bảng trên
   ảnh chụp: lệch quá 2 mỗi kênh là kính sai chỗ hay sai độ.
   Phím Super (M5) phải thử bằng bàn phím thật. Trên Xfce, phím Super đi qua xcape (`caramos-super-key` của
   caramos-ota); phím gửi từ máy chủ (`virsh send-key`) chưa chắc tới được xcape. Để chụp menu thì bấm nút Start
   bằng chuột ảo.
6. **Control Center (C1-C4), lịch (C5), thông báo (C6).** Mở, cắt khung và một ô; mở một trang thứ hai (Wi-Fi).
   Lịch: chụp hai bản (bấm đồng hồ, đưa chuột ra xa), rồi `python3 tools/qa/calendar.py CIN.ppm XFCE.ppm X0 X1 ACCENT`
   (X0..X1: cột màn hình có lịch; ACCENT: màu hôm nay). Thẻ, ô hôm nay, góc bo và các hàng phải lệch tối đa 1 px. Chụp
   cùng một ngôn ngữ: máy ảo Xfce để giao diện tiếng Anh, ngày âm tiếng Anh dài hai dòng, đẩy cả tháng xuống 18 px;
   chạy lại xfce4-panel với `LANGUAGE=vi` để chụp. Trỏ "Cài đặt Ngày và Giờ" trên hai bản: ô sáng cùng hộp và màu.
7. **Cửa sổ (W1-W3), màn hình nền (D1-D3), Tệp (F1).** Mở Tệp, phóng to; xem tiêu đề, nút, thanh bên.
8. **Chữ trong CaramOS Looks (T1).** Mở từng trang (`caramos-customize --page <phần>`): không có giá trị nào người
   dùng không biết là gì.
9. **1920x1080.** Làm lại bước 2 và 3.1 ở 1920x1080 cho ít nhất kiểu CaramOS và kiểu Windows; trả máy về độ phân giải
   cũ.
10. **Ứng dụng đang mở (B26).** Phần tự động chụp thanh khi không có cửa sổ nào, nên không thấy dấu dưới ứng dụng.
    Chạy `tools/qa/vm/apps.sh open` ở hai bản (Soạn thảo văn bản, rồi Máy tính ở trước), đưa chuột ra giữa màn hình,
    chụp. Cắt thanh dưới hai ứng dụng, phóng 4 lần: dấu cùng hình, cỡ, màu, chỗ. Trỏ vào Máy tính, chụp: dấu vẫn còn,
    ô sáng như B1. `apps.sh close` sau khi chụp. Thêm ứng dụng mở thì docklike thêm nút: nhớ đóng hết trước khi chạy
    phần tự động.

Cắt ảnh: cùng một khung ở hai bản, phóng 3 lần (`report.py` làm sẵn cho thanh). Mỗi lỗi một ảnh cắt.

Không tính là lỗi: ngày kiểu "CN 20 thg 12" trong giao diện tiếng Anh của máy ảo Xfce. Máy đó để `LC_TIME` tiếng
Việt, nên đó là cài đặt của máy, không phải của kiểu.

## 3b. Bộ nhớ và CPU (H1–H3)

Chạy khi thay đổi đụng tới thứ ở lại sau khi áp kiểu: theme GTK, theme cửa sổ, icon, font, hình nền, extension của
Cinnamon, plugin Xfce, chương trình chạy nền. Mỗi bản một máy ảo, tự đăng nhập sau khi khởi động lại, không mở cửa
sổ nào; máy chủ không chạy việc nặng khác (test, dựng gói) lúc đo.

```bash
export QA_RUN="/đường/dẫn/CaramOS/tools/vm-dev.sh run"   # chạy một script trong máy ảo, như mục 2
QA_SWITCH=1 tools/qa/perf.sh /tmp/qa-perf cin caramos-classic caramos caramos-dark win-light win-dark \
  mac-light mac-dark hypr-light hypr-dark unity-light unity-dark
tools/qa/perf.py /tmp/qa-perf       # bảng, dòng FAIL, mã thoát 1 khi quá ngân sách
```

Mỗi lần đo mất khoảng 5 phút (khởi động, 180 s chờ, 60 s đo CPU): 11 kiểu x 3 lần là gần 3 giờ mỗi bản. Thay đổi chỉ
đụng một kiểu thì đo `caramos-classic` và kiểu đó. Bảng ghi PSS của các chương trình chính của desktop (cinnamon, Xorg,
nemo-desktop, xfce4-panel, xfwm4, xfdesktop) để biết chương trình nào làm tăng. Kiểu quá ngân sách thì so từng chương
trình của hai file `perf/*.txt` (dòng `RAMJSON`, mục `procs`).

## 4. Xếp loại và báo cáo

- **Chặn**: hỏng, không đọc được, hay lùi so với trước.
- **Cao**: chỗ lệch chủ dự án thấy ngay (padding một bên, khác hình ở một bản). Sửa trước khi gộp.
- **Vừa**: cải thiện cho PR sau.
- **Nhỏ**: chi tiết rất nhỏ.

Báo cáo: bảng FAIL trước (mã tiêu chí, thành phần, bản, kiểu, sáng hay tối, số đo, đường dẫn ảnh cắt), rồi những gì
đã sửa (PR), rồi những ô của ma trận chưa kiểm và vì sao. PR gắn `sheet.png` hay ảnh cắt trước và sau.

## 5. Sau khi kiểm

- Trả máy ảo về kiểu nó dùng trước khi kiểm, ở độ phân giải cũ.
- Xoá ảnh chụp tạm.

## 6. Nhật ký soát

Ghi mỗi lần chạy cả ma trận: ngày, `main` ở commit nào, lỗi tìm thấy (Cinnamon riêng, Xfce so với Cinnamon riêng), PR
đã sửa, và những gì còn lại.

### Lần chạy đầu, 20/12 (trước PR #306)

Xfce so với Cinnamon (kiểu Windows trước, rồi mọi kiểu):

- Góc phải: ô sáng của Control Center có khoảng bên trái, không có bên phải; Lotus không có khoảng; khoảng giữa các
  icon không đều. Sửa ở #306.
- Tấm sau icon ứng dụng, nút Start, đường kẻ của thanh, khoảng hai bên icon của Control Center và Góp ý khác
  Cinnamon. Sửa ở #308.
- Icon ứng dụng cao hơn đường giữa thanh 2,5 px. Sửa ở #310.

Cinnamon so với tài liệu:

- Hôm nay và nút Start sáng cả bề cao thanh; ô sáng của thanh trên vuông góc; Hôm nay có khoảng bên phải rộng hơn
  bên trái. Sửa ở #307.
- Kiểu CaramOS: quả khế sáng một ô vuông; viên giờ lệch; các viên sát nhau; ngày âm mất màu sau mỗi phút. Sửa ở
  #309.
- Tấm sau icon ứng dụng lệch trong ô (6 px trên, 1 px dưới). Sửa ở #310.

### Vòng soát 1, 20/12 (`main` sau #311)

Cinnamon so với tài liệu:

- Hyprland: viên bo sai, Control Center cách 8 px thừa, đồng hồ giữa sáng cao hết đảo. Sửa ở #312.
- Unity: mọi ô sáng của thanh trên thấp 4 px và bị cắt ở mép dưới; khay sáng thành viên tròn trắng. Sửa ở #313.
- Unity sáng: Start và thùng rác sáng màu đen 6 % trên thanh tối, không thấy. Sửa ở #314.

Xfce so với Cinnamon:

- Hyprland: đảo, viên và chấm không gian làm việc khác chỗ, khác cỡ; chấm của không gian trống bị mờ ở mọi thanh
  Xfce. Sửa ở #312.
- macOS, Unity, thanh trên: Control Center và đồng hồ sáng mờ cao hết thanh; nút Start là vòng tròn 16 px; Góp ý
  hẹp, sát mép. Sửa ở #313.
- Unity, thanh trái: ô ứng dụng phẳng, cách nhau 60 px; quả khế 32 px; thùng rác ở đáy màn hình. Sửa ở #314.

Không phải lỗi của kiểu: Xfce hiện chữ "Desktop" ở thanh trên khi màn hình nền đang được chọn (Cinnamon cũng hiện
"Màn hình nền" khi bấm vào màn hình nền; sau khi đăng nhập Cinnamon chưa chọn cửa sổ nào nên không hiện gì). Phím
Super không mở menu Start trên Xfce: `caramos-super-key` của caramos-ota, ngoài Looks, đã báo.

### Vòng soát 2, 20/12 (`main` ở ff355fc, sau #314)

Cinnamon so với tài liệu:

- Unity: quả khế và thùng rác sáng rộng 63 px từ sát mép màn hình, bo 6 và 14, cạnh ô ứng dụng 54 px bo 11 (B1,
  B3, B6). Sửa ở PR của vòng này: sáng đúng hình ô.
- CaramOS cổ điển: chữ đồng hồ cách mép ô sáng 4 px (mọi ô khác 8 px); ô sáng của ứng dụng gần như không thấy, ngả
  hồng; nút Start không sáng khi trỏ chuột. Kiểu này không qua CSS của Looks (`docs/system-design.md`, "Kiểu CaramOS
  cổ điển"): ghi lại, sửa ở repo CaramOS khi chủ dự án đồng ý.
- macOS: thùng rác cách vạch 26 px, vạch cách ứng dụng cuối 18 px; thùng rác cách đầu phải Dock 24 px, icon đầu cách
  đầu trái 16 px (theme cho applet thùng rác 8 px mỗi bên). Sửa ở #317 (B25).
- Windows: nhóm Start và ứng dụng lệch trái 2 px so với giữa màn hình. Sửa ở #316 (B24).

Xfce so với Cinnamon:

- macOS: mỗi ứng dụng trên Dock xa hơn ứng dụng trước 4 px (docklike tự đặt khoảng bằng bề dày panel chia 10, ở
  Dock 84 px là 8 px). CaramOS: 1 px mỗi ứng dụng. Thanh Windows đặt ở trên: 4 px; icon 32 px: 1 px; khối tách
  rời: 6 px (đo CSS). Vạch trước thùng rác cách ứng dụng cuối 21 px (Cinnamon 18), thùng rác lệch 3 px, và hai
  hộp nằm cạnh nhau đổ bóng lên nhau: một dải xám hai bên vạch. Sửa ở #317: mọi thứ trên Dock cùng chỗ với Cinnamon
  (lệch 1 px như nhau, do làm tròn chỗ giữa màn hình).
- macOS, Unity: icon thùng rác sáng lên khi trỏ chuột (hiệu ứng icon của GTK); Cinnamon không. Sửa ở #317.
- Windows: nhóm Start và ứng dụng lệch phải 4 px so với giữa màn hình. Sửa ở #316.
- CaramOS cổ điển: nút Start lệch phải 4 px; ô sáng của ứng dụng là vòng tròn xám, Cinnamon là ô gần như không thấy.
  Như trên: ngoài Looks.

Không phải lỗi: máy ảo Xfce dùng giao diện tiếng Anh nên chữ của Hôm nay và viên ngày khác máy Cinnamon ("Sunday,
20 Dec", "Chủ nhật, 20/12"), nên ô sáng của chúng khác bề ngang. Ở kiểu CaramOS trên Cinnamon, chú thích (tooltip)
che ô sáng vì máy chủ bận lúc chụp: chạy lại kiểu đó.

### Vòng soát 3, 20/12 (`main` ở 3718818 sau #317, rồi 3176e5f sau #323)

Phần tự động chụp thanh khi không có cửa sổ nào, nên ba vòng trước chưa từng thấy dấu dưới ứng dụng đang mở. Vòng
này mở hai ứng dụng (bước 3.10).

Xfce so với Cinnamon:

- Dấu ứng dụng đang mở (B26) do docklike tự vẽ ở mép panel, theo cỡ của nó. Windows: ứng dụng đang dùng và ứng dụng
  chạy sau cùng một vạch 8 × 3 px sát mép màn hình, thấp hơn Cinnamon 4 px (Cinnamon: viên 16 × 3 px màu nhấn và
  viên 6 × 3 px xám). macOS: nửa chấm xám và nửa chấm xanh cắt ở đáy nút, Cinnamon là chấm đen 5 px. CaramOS: dấu
  của dải hẹp hơn 2 px (14 và 4 px) và cao hơn 3 px. Sửa ở PR của vòng này: Looks vẽ đúng dấu của Cinnamon, cùng chỗ;
  đo lại trên hai máy ảo: cùng hàng, cùng cỡ, cùng màu; lệch ngang 1 px ở CaramOS và macOS như mọi icon ở đó.

Đọc lại bốn tài liệu với mã sau #318: thêm `xfce_css_marks()` và các token của dấu (`MARKS`, `MARK_*`), dòng
`caramos-launcher` trong bảng CSS riêng của plugin, Nemo là trình mở thư mục trên Xfce; đổi chỗ đối chiếu sang
`main` mới nhất.

Chạy lại phần tự động: 11 kiểu, hai bản, 1280 x 800; CaramOS và Windows sáng thêm ở 1920 x 1080. Trên thanh, kiểu
CaramOS đạt. Còn lại là những thứ đã biết, không phải lỗi mới:

- Windows: các ô sau Góp ý và hỗ trợ lệch 9 đến 15 px (X8).
- CaramOS: viên mạng và âm lượng báo B4, padding đo được 12 hay 13 px bên trái, 15 hay 16 px bên phải. Hộp của viên
  đều; sóng âm của icon âm lượng nhạt dần bên phải nên `measure.py` thấy nội dung hẹp hơn.
- "Sáng trên Cinnamon, không có trên Xfce" (WARN): icon khay hai máy ảo không giống nhau (Bluetooth, bàn phím).
- Unity: thanh trên lệch 2 px ở padding.
- Chú thích (tooltip) đè lên ô sáng lúc chụp ở CaramOS tối và CaramOS 1920 x 1080: trên Xfce chú thích là viên xám bo
  tròn sát mép thanh, đo thành ô sáng cao 44 px (X18). Chụp lại thì ô sáng đúng.

Phần kiểm bằng mắt mở thêm Control Center, lịch, menu Start, cửa sổ và Tệp tin trên hai bản, CaramOS và Windows.

Cinnamon so với tài liệu:

- Control Center kiểu Windows màu cam, không có hình của Windows 11. Sửa ở #322: màu nhấn của Fluent (#005fb8), thẻ bo
  8, nút đầu 32 px, ô 46 px viền 1 px, thanh trượt 4 px.
- Bảng ứng dụng CaramOS trong suốt 30 %: icon App Center và Tệp tin trên màn hình nền hiện qua menu (M7). Sửa ở #323:
  kính hình nền, chủ dự án chọn ngày 20/12.
- Lịch kiểu Unity: hôm nay không tô màu nhấn (C5). Sửa ở #327: hôm nay màu nhấn của kiểu ở hai bản.
- Thanh trượt Control Center kiểu nhanh ở 100 %: góc vuông sáng quanh đầu tròn (cách `slider.js` của Cinnamon vẽ khi
  bán kính tay nắm là 0). Sửa ở #326: đầu tròn ở mọi mức, hai bản lệch tối đa 1 px.
- Lịch kiểu CaramOS và Hyprland bo 12 px (khung menu), Control Center cạnh nó bo 24; dòng "Cài đặt Ngày và Giờ" cách
  tuần cuối 89 px ở kiểu CaramOS (vạch ngăn là một dòng menu cao 38 px) nhưng 59 px ở kiểu Windows; kiểu Unity có ô
  ngày vuông. Sửa trong PR lịch (20/12): bo như Control Center, chân lịch như nhau ở mọi kiểu, ô ngày tròn.
- Control Center kiểu Windows sát mép màn hình; Windows 11 để bảng cách mép 12 px. Câu hỏi cho tài liệu, chưa đổi.

Xfce so với Cinnamon:

- Thanh tiêu đề cửa sổ có nút "⋯" mà Cinnamon không có. Sửa ở #319.
- Control Center kiểu nhanh: thẻ, ô và thanh trượt nhỏ hơn Cinnamon (ô 48 px thay 56, thanh trượt mảnh). Sửa ở #320:
  mọi phần lệch tối đa 1 px.
- Control Center kiểu Windows: thẻ của plugin, không có hình Windows 11. Sửa ở #322: thẻ 382 px, nút đầu 35 x 32 px,
  ô 163 x 48 px, viền và màu như Cinnamon.
- Tệp tin (Nemo) trên Xfce có thanh menu, bảng bên là cây thư mục. Sửa ở #321: kiểu nào cũng bỏ thanh menu và để bảng
  bên là "Địa điểm" như Cinnamon; kiểu CaramOS gốc (trả mọi thứ về mặc định) trả lại.
- Menu Start lộ thứ phía sau. Sửa ở #323 và https://github.com/VN-Linux-Family/CaramOS/pull/234 (plugin dựng trong máy
  ảo): ở năm điểm trong bảng, màu bằng Cinnamon, lệch tối đa 1 mỗi kênh.
- Chưa sửa, ghi vào giới hạn hay để vòng sau:
  - lịch (mọi kiểu): thẻ rộng 296 px (Cinnamon 260), cột ngày cách 38 px (32), ô hôm nay 38 × 40 bo 12 (28 × 37 tròn),
    số ngày đậm vừa, đầu lịch đen, có vạch trên chân lịch, ô sáng của chân lịch hình viên thuốc. Sửa ở
    https://github.com/VN-Linux-Family/CaramOS/pull/236 (bề ngang của plugin lấy từ CSS) và PR lịch của Looks (20/12):
    đo bằng `tools/qa/calendar.py`, mọi số đo lệch tối đa 1 px; hôm nay màu nhấn đã sửa ở #327;
  - lịch kiểu macOS và Unity (vòng 2, 20/12): Cinnamon rộng 296 px ở macOS (theme đệm tháng 1.75em), có vạch trên
    chân lịch (viền của vạch ngăn), Unity 269 px với ô ngày 31 px (Cinnamon-Delight: 2.2em), mũi tên mảnh; Xfce là thẻ
    xám của plugin, bo 28. Sửa ở PR lịch macOS và Unity: mọi kiểu dùng khoảng cách của theme gốc (caramos-light),
    thẻ Xfce màu và bo như khung menu của kiểu (macOS #f5f5f5, tối #323232; Unity tím nhạt Cinnamon-Delight; bo 12).
    Đo: ba kiểu CaramOS, macOS, Unity trên Cinnamon rộng 260, cao 461–462, mọi hàng lệch tối đa 1 px; Xfce như vậy;
  - Hiện màn hình nền kiểu Windows (vòng 2 tự động, 20/12): Cinnamon chỉ hiện vạch 1 px của applet, cao 23 px ở giữa
    hộp 8 px, không sáng (B15); Xfce sáng và có vạch, nhưng rộng 11 px. Sửa ở PR Hiện màn hình nền: hai bản cùng một
    dải 8 px, trỏ vào thì sáng màu ô sáng của khay, vạch `LINE` ở mép trái cao hết dải;
  - menu Start kiểu Hyprland trên Xfce bo tròn, không viền tím (vòng 2, 20/12): sửa bằng `launcher-4` của plugin
    2.20.0 (`frame`, `frame-colors`), giới hạn X19 chỉ còn cho plugin cũ. Icon màn hình nền: Xfce đặt lưới cao hơn 12 px và hàng thưa hơn Cinnamon (xfdesktop và
    nemo-desktop tự xếp; chưa có tiêu chí);
  - Control Center kiểu macOS (X15), bảng bật lên cách mép 4 px (X17);
  - ô tìm của bảng ứng dụng: viên màu và chữ lệch trái 6 px (X5);
  - chú thích (X18);
  - đường kẻ trên thanh Windows ở y 751, Cinnamon 752: trong ±1 px (X13).

### Phân loại FAIL của lần chạy 20/12 tối (11 kiểu, hai bản, 1280 x 800)

Ảnh cắt khay của bốn kiểu, Cinnamon trên, Xfce dưới, xếp chồng để so. Từng FAIL:

- CaramOS (14) và CaramOS tối (17): nhiễu đo. Khay Cinnamon có thêm hai icon (Hàng đợi in, ứng dụng chụp màn hình),
  khay Xfce chỉ có Lotus, vì hai máy ảo chạy ứng dụng khác nhau. Các viên dời chỗ, nên B3, B4, B7 và P1 so viên này với
  viên khác. Viên ngày "12/11" trên Xfce, "12/11 âm" trên Cinnamon cũng không phải lỗi: máy ảo Xfce dùng tiếng Anh, và
  plugin chỉ thêm "âm" khi giao diện là tiếng Việt (`cc-look.c`, `cc_lunar_is_vietnamese`), như applet của Cinnamon.
  Muốn đo được thì hai máy ảo phải chạy cùng ứng dụng có icon khay.
- CaramOS cổ điển (8): phần lớn là khay khác nhau, như trên. Còn một chỗ khác thật: đồng hồ của Xfce đệm 8 px hai bên,
  Cinnamon đệm 4 và 5 px, và chữ ngày cách icon màn hình xa hơn (G9).
- Windows sáng và tối (5): các ô sau Góp ý và hỗ trợ lệch 6 đến 12 px (X8, G3).
- macOS tối (2): hai viên cuối của thanh trên lệch 4 px. Đây là ô Góp ý trên thanh trên (X8, G3).
- Unity sáng (6) và tối (7): thanh trên đệm 10 px, Cinnamon 8 px (đã thấy ở vòng 3), và ô sáng của ứng dụng thứ tám
  trên thanh dọc khác màu (#504536 và #463429). Cả hai là chỗ khác thật (G9).
- Hyprland sáng (2): icon âm lượng có sóng âm nhạt dần bên phải, nên `measure.py` đo nội dung hẹp hơn, như viên âm
  lượng của CaramOS ở vòng 3. Nhiễu đo.


### Góp ý và hỗ trợ là nút của plugin, 21/12 (G3, X8)

Plugin có `feedback-1` (xfce4-caramos-plugin 2.20.0). Chạy phần tự động trên 11 kiểu, hai bản, 1280 x 800. Đo ô sáng
khi trỏ chuột vào Góp ý, và icon (mép mực) lúc nghỉ:

| Kiểu | Ô sáng Cinnamon | Ô sáng Xfce | Icon Cinnamon | Icon Xfce |
|---|---|---|---|---|
| CaramOS, CaramOS tối | 1228–1268 | 1228–1268 | 18 px, 1239 | 18 px, 1239 |
| Windows sáng, tối | 1237–1271 | 1237–1271 | 16 px, 1246 | 16 px, 1246 |
| macOS sáng, tối | 1238–1272 | 1238–1272 | 16 px, 1247 | 16 px, 1247 |
| Unity sáng, tối | 1238–1272 | 1238–1272 | 16 px, 1247 | 16 px, 1247 |
| Hyprland sáng | 1222–1262 | 1222–1262 | 18 px, 1233 | 18 px, 1233 |
| CaramOS cổ điển | 1246–1271 | 1234–1259 | 16 px, 1251 | 16 px, 1239 |

Ô sáng của CaramOS cổ điển cùng cỡ (26 x 40) và cùng cách đầu đảo 7 px; cả cụm lệch trái 12 px vì dải Hiện màn hình
nền 12 px của Xfce (G9). Trước đây nút launcher lệch 26 px. Kiểu Windows: viên giờ ngay trước Góp ý hẹp hơn 5 px là
do giờ khác nhau lúc chụp (chữ số rộng khác nhau), không phải lỗi. Hyprland: icon cùng màu chữ đảo của Xfce, Cinnamon
đen hơn (G9).
