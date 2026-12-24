# Tiêu chí nghiệm thu của CaramOS Looks

Một thay đổi giao diện chỉ được gọi là xong khi mọi dòng dưới đây đạt, ở mọi ô của ma trận, hoặc dòng không đạt đã
được ghi rõ trong báo cáo (thành phần, bản, kiểu, sáng hay tối, đo được bao nhiêu, ảnh cắt).

Giá trị cụ thể của từng kiểu nằm ở `docs/design-system.md`. Cách đo nằm ở `docs/qa.md`. Mỗi tiêu chí có mã để báo cáo
và PR gọi tên. Cột "Đo" ghi: **tự động** (`tools/qa/report.py` báo FAIL), hay **mắt** (người kiểm cắt ảnh và đo).

## Ma trận

- Kiểu: CaramOS, Windows, macOS, Hyprland, Unity, CaramOS cổ điển. Mỗi kiểu cả sáng và tối.
- Bản: Cinnamon và Xfce.
- Độ phân giải: 1280x800 và 1920x1080.
- Thay đổi một phần dùng chung (thanh, khay, icon, engine) là chạm mọi kiểu.

## Sai số

| Thứ | Sai số |
|---|---|
| Kích thước, lề, padding, khoảng cách | ±1 px |
| Bo góc (đo trên ảnh, `measure.py` cộng thêm khoảng 1 px vì mép khử răng cưa; mép của Cinnamon đọc tròn hơn GTK khoảng 2 px) | ±2 px |
| Màu, mỗi kênh 0–255 | ±10 |
| Giữa Cinnamon và Xfce | như trên, so từng ô sáng với ô sáng tương ứng (P1); chỗ bắt đầu dọc theo thanh ±2 px |

"Ô sáng" là khoảng nền sáng lên khi trỏ chuột vào một thứ trên thanh (hover), hay khi nó đang mở (checked).
"Nội dung" là icon hay chữ trong ô sáng.

## B. Thanh: thanh tác vụ, thanh trên, thanh dọc

| Mã | Tiêu chí | Đo |
|---|---|---|
| B1 | Mọi ô sáng trên một thanh cao bằng nhau. Kiểu nào cho phép hai nhóm cao khác nhau thì `design-system.md` ghi rõ nhóm đó (ví dụ tấm sau icon ứng dụng chừa chỗ cho dấu ứng dụng đang mở bên dưới) | tự động |
| B2 | Ô sáng nằm giữa bề dày của thanh: khoảng tới mép trên bằng khoảng tới mép dưới, tính từ dưới đường kẻ của thanh nếu có. Thanh nổi (đảo tách rời): tính trong phần thanh nhìn thấy, không kể khoảng "Cách mép màn hình". Tấm sau icon ứng dụng cũng nằm giữa thanh | tự động |
| B3 | Mọi ô sáng trên một thanh cùng bo góc, cùng hình: không ô tròn cạnh ô vuông, không viên thuốc cạnh chữ nhật, trừ khi kiểu ghi thế | tự động |
| B4 | Khoảng từ nội dung tới mép trái ô sáng bằng khoảng tới mép phải | tự động |
| B5 | Nội dung nằm giữa ô sáng theo chiều dọc (chữ được lệch 1 px vì phần dưới dòng) | tự động |
| B6 | Không ô sáng nào chạm mép màn hình: cách ít nhất 2 px; Hôm nay và góc phải cách đúng như `design-system.md` ghi | tự động |
| B7 | Khoảng giữa hai ô sáng cạnh nhau đều nhau, và khoảng giữa nội dung của hai thứ cạnh nhau trong khay đều nhau, kể cả qua ranh giới hai plugin (khay, Control Center, đồng hồ, Góp ý và hỗ trợ). Một applet ẩn không được để lại khoảng trống | tự động (giữa hai ô sáng) và mắt (giữa nội dung) |
| B8 | Lúc nghỉ, thứ nào không có viên thì không có nền: không hộp vuông, không vệt sáng hơn sau một phần của viên | mắt |
| B9 | Icon trong khay cùng cỡ (token `tray.icon`), cùng kiểu (cùng là symbolic một màu), cùng màu với chữ của thanh. Biết tên từng icon (một icon lạ là của ứng dụng nào) | mắt |
| B10 | Chữ trên thanh (Hôm nay, đồng hồ, phần trăm pin, tên cửa sổ): Be Vietnam Pro, nét thường (400) ở mọi kiểu; cỡ theo `design-system.md` | mắt |
| B11 | Độ tương phản của chữ với nền thật của nó ít nhất 4,5:1, của icon ít nhất 3:1. Thanh trong suốt: kiểm trên hình nền sáng và hình nền tối | mắt |
| B12 | Khi bấm và khi đang mở, ô sáng giữ đúng hình và chỗ của lúc hover, chỉ đổi màu (màu "đang mở" của kiểu) | mắt |
| B13 | Bấm một thứ ở góc phải rồi ở góc trái: các ứng dụng ở giữa vẫn sáng rõ như trước (Xfce: panel giữa vẫn nổi trên thanh) | mắt |
| B14 | Nút Start sáng cùng hình, cùng cỡ với ô của một ứng dụng bên cạnh khi Start đứng cùng các ứng dụng | tự động (B1, B3) |
| B15 | Hiện màn hình nền (góc phải): một dải mảnh ở sát mép phải, sáng lên khi trỏ vào, có vạch mảnh bên trái | mắt |
| B16 | Đường kẻ của thanh (`bar.line`): 1 px, ở cạnh phía giữa màn hình, cùng màu ở hai bản trong cả sáng và tối (lấy màu một điểm của đường kẻ, ngoài các ô sáng); ở chế độ tối đường kẻ sáng hơn thanh | mắt |
| B17 | Đổi sáng sang tối rồi tối sang sáng mà không đăng xuất: mọi màu trên thanh đổi theo ngay (Xfce: không còn màu của chế độ trước ở đường kẻ, ô sáng, nút Start) | mắt |
| B18 | Viên ngày (kiểu CaramOS): phần âm lịch nhạt hơn ngày dương (62 %), mùng 1 và rằm màu cam, ở cả sáng và tối, và vẫn vậy sau khi đồng hồ đổi phút (chụp sau khi phút đổi) | mắt |
| B19 | Icon ứng dụng, quả khế, icon khay và chữ trên một thanh nằm trên cùng một đường giữa của thanh, ±1 px (B2 và B5 của mọi ô sáng đạt thì điều này đạt) | tự động (B2, B5) |
| B20 | Chấm không gian làm việc: cùng cỡ, cách đều nhau, nằm giữa bề dày của đảo; chấm đang dùng dài hơn, màu theo kiểu (Hyprland: màu dấu ứng dụng); các chấm khác cùng một màu, không gian trống cũng vậy (Cinnamon không phân biệt); trỏ chuột thì chấm đậm hơn, không có ô sáng quanh nó | mắt |
| B21 | Thanh trên (macOS, Unity): mọi ô sáng cao `height - icon - 6` (22 px ở thanh 26 px), cách mép trên và mép dưới bằng nhau, bo 6, màu là màu chữ của thanh ở 10 % trên cả thanh sáng lẫn thanh tối; nút Start cách mép trái màn hình 9 px, Góp ý cách mép phải 8 px, cả hai rộng 34 px như Cinnamon; khi trỏ vào Control Center hay đồng hồ chỉ ô sáng đó đổi màu, không có vùng mờ cao hết thanh quanh nó | tự động (B1, B2, B3, P1) và mắt |
| B22 | Thanh dọc (Unity): quả khế, mọi ô của ứng dụng, vạch và thùng rác ở cùng chỗ trên hai bản, ±1 px; ô của ứng dụng là cùng một hình vẽ (viền kính, mũi tên), cách nhau `icon + gap` px (58 px); thùng rác ngay sau ứng dụng, sau một vạch; khi trỏ chuột, quả khế và thùng rác sáng đúng hình ô của ứng dụng (B1, B3), cách mép màn hình như ô | tự động (so ảnh hai bản theo hàng) và mắt |
| B23 | Ô sáng khi trỏ chuột nhìn thấy được trên chính màu của thanh: thanh tối thì ô sáng hơn thanh, thanh sáng thì ô tối hơn, ở cả chế độ sáng và tối (thanh tối trong chế độ sáng như Unity) | mắt, và tự động (B1–B4 tìm được ô) |
| B24 | Nhóm Start và ứng dụng ở giữa thanh (kiểu Windows) nằm giữa màn hình: khoảng từ mép trái màn hình tới mép trái tấm đầu (Start) bằng khoảng từ mép phải tấm cuối tới mép phải màn hình, ±1 px, ở cả hai bản | tự động (P1: cùng chỗ trên hai bản) và mắt (cộng hai mép, so với bề ngang màn hình) |
| B25 | Dock (macOS): icon cách đều `icon + gap` px; icon đầu cách mép trái của Dock bằng thùng rác cách mép phải; vạch trước thùng rác cách đều icon ứng dụng cuối và thùng rác; mọi icon ở cùng chỗ trên hai bản ±1 px | tự động (`tools/qa/shift.py`, so ảnh hai bản theo cột) và mắt (mép Dock) |
| B26 | Dấu ứng dụng đang mở, với hai ứng dụng mở (một ở sau, một đang dùng): trên hai bản cùng hình, cùng cỡ, cùng màu, cùng chỗ ±1 px; dấu của ứng dụng đang dùng khác dấu của ứng dụng chạy sau đúng như Cinnamon vẽ (kiểu thanh và kệ: viên 16 × 3 px màu dấu, viên 6 × 3 px màu chữ phụ). Trỏ vào ứng dụng: dấu vẫn ở đó | tự động (`tests/test_xfce.py`: hình, cỡ, màu, chỗ trong CSS) và mắt (`tools/qa/vm/apps.sh open`, cắt dưới hai ứng dụng, phóng 4 lần) |

## M. Menu Start

| Mã | Tiêu chí | Đo |
|---|---|---|
| M1 | Cùng loại menu ở hai bản (lưới, danh sách, Launchpad, Windows 11). Whisker chỉ ở CaramOS cổ điển | mắt |
| M2 | Chỗ mở (góc, giữa), bề ngang, bề cao, số cột, số dòng theo `design-system.md`; không gì bị cắt | mắt |
| M3 | Bo góc khung, bo góc ô ứng dụng, màu nền, viền mảnh, bóng theo token | mắt |
| M4 | Ô tìm kiếm: chữ gợi ý bằng ngôn ngữ của phiên; gõ tiếng Việt có dấu được | mắt |
| M5 | Mở bằng bấm nút Start và bằng phím Super; khế xoay ở kiểu có khế động | mắt |
| M6 | Mục đang trỏ: một ô sáng bo góc theo token, cùng màu hover của kiểu | mắt |
| M7 | Không thấy hình gì đang sống phía sau menu Start (icon màn hình nền, cửa sổ, chữ). Bảng ứng dụng CaramOS: trong bảng là hình nền đã làm mờ đúng chỗ (màu đo được bằng màu bảng phủ lên ảnh mờ theo "Độ trong suốt", ±2 mỗi kênh); 0 % thì đặc. Menu của kiểu khác: đặc. Bảng bật lên khác còn trong suốt (`design-system.md`, mục 4): báo cáo ghi chúng cho kiểu CaramOS | mắt, `qa.md` bước 5 |
| M8 | Bảng ứng dụng: chuột phải vào ứng dụng (hay phím Menu) có "Ghim lên đầu menu" / "Bỏ ghim" khi kiểu có hàng ghim, "Đưa ra màn hình nền" khi chưa có biểu tượng ở đó, "Gỡ cài đặt". Nút nguồn ở cuối ô tìm: Ngủ, Khởi động lại, Tắt máy, Đăng xuất; ba mục sau hỏi lại (không có ở kiểu Hyprland). Menu nhỏ nằm trọn trong bảng, cách mép 8 px, kể cả ở cột cuối; khung, màu và phông theo bảng; Esc hay bấm chỗ khác chỉ đóng menu nhỏ. Start kiểu Windows 11 và Launchpad: chuột phải (hay phím Menu) vào ứng dụng cũng có "Đưa ra màn hình nền" và "Gỡ cài đặt", cùng cách đóng; thư mục, tệp, gợi ý của App Center thì không | mắt |

## C. Control Center và lịch

| Mã | Tiêu chí | Đo |
|---|---|---|
| C1 | Khung: bo góc, lề trong, màu nền, viền và bóng theo token của kiểu (Windows: 8 px) | mắt |
| C2 | Ô bật tắt: cùng cao, cùng bo góc; ô đang bật tô màu nhấn, chữ trên đó đọc được | mắt |
| C3 | Trang thứ hai (Wi-Fi, âm thanh, Bluetooth...): cùng bề ngang với trang đầu, có nút quay lại, cùng lề | mắt |
| C4 | Thanh trượt: cùng độ dày, cùng nút kéo ở hai bản | mắt |
| C5 | Lịch (bấm đồng hồ): ngày âm dưới ngày dương, mùng 1 và rằm màu cam; hôm nay tô màu nhấn. Hai bản: cùng bề ngang, ô hôm nay cùng cỡ và chỗ, mọi hàng cùng chỗ tính từ mép trên của thẻ, cùng góc bo; "Cài đặt Ngày và Giờ" cùng chỗ, ô sáng khi trỏ cùng hình và màu (lệch tối đa 1 px, chụp cùng một ngôn ngữ) | đo (`tools/qa/calendar.py`) |
| C6 | Thông báo: hiện ở góc kiểu chọn, bo góc và màu theo token | mắt |

## W. Cửa sổ, màn hình nền, trình quản lý tệp

| Mã | Tiêu chí | Đo |
|---|---|---|
| W1 | Theme cửa sổ, phông và cỡ chữ tiêu đề theo kiểu (`design-system.md`, mục Cửa sổ) | mắt |
| W2 | Nút đóng, phóng to, thu nhỏ: bên trái hay phải, hình (ba chấm của macOS) theo kiểu | mắt |
| W3 | Cửa sổ phóng to: có hay không có thanh tiêu đề theo kiểu | mắt |
| D1 | Chữ dưới icon màn hình nền: trắng có bóng trên mọi hình nền; mục đang chọn trong ô bo góc màu nhấn | mắt |
| D2 | Hình nền là hình của kiểu, không còn hình của kiểu trước | mắt |
| D3 | Bộ icon theo kiểu ở mọi chỗ (menu, thanh, khay, trình quản lý tệp); không ô vuông thiếu icon | mắt |
| F1 | Trình quản lý tệp theo kiểu (Explorer, Finder, CaramOS): thanh bên, thanh công cụ, bo góc theo theme | mắt |

## T. Chữ và lời

| Mã | Tiêu chí | Đo |
|---|---|---|
| T1 | Không hiện một giá trị người dùng không biết là gì. Lựa chọn giữ cài đặt của máy tên "Mặc định của máy", và ghi giá trị thật ngay trong ô chọn khi biết: "Be Vietnam Pro (mặc định của máy)". Không còn chữ "Như trong cài đặt" | mắt |
| T2 | Lời tiếng Việt trước, kiểu nói thường; bản tiếng Anh đủ (`tests/test_words.py`) | tự động |
| T3 | Không có chữ bị cắt hay đè lên nhau ở 1280x800 | mắt |

## P. Hai bản giống nhau

| Mã | Tiêu chí | Đo |
|---|---|---|
| P0 | Cinnamon đạt mọi tiêu chí trên trước khi làm mẫu cho Xfce. Chỗ Cinnamon sai thì sửa Cinnamon, rồi Xfce theo, trong cùng một PR; không chép lỗi của Cinnamon sang Xfce. Báo cáo ghi lỗi của Cinnamon riêng, trước lỗi khác nhau giữa hai bản | tự động (dòng `cinnamon:` của `report.py`) và mắt |
| P1 | Mỗi ô sáng trên Cinnamon có ô sáng tương ứng trên Xfce: ô cùng chỗ trước (chung ít nhất 60 % bề ngang của ô ngắn hơn), rồi theo thứ tự (tính từ đầu thanh với phần đầu, từ cuối thanh với phần cuối, gần nhất ở giữa): cùng chỗ trên màn hình (mép trên và mép dưới, tính bằng toạ độ màn hình chứ không từ mép panel; chỗ bắt đầu dọc theo thanh khi nội dung như nhau), cùng cao, cùng khoảng tới mép thanh, cùng padding, cùng bo góc, cùng màu; cùng rộng khi nội dung như nhau (chữ tiếng Việt trên máy này, tiếng Anh trên máy kia thì chỉ so padding). Ô chỉ có ở một bản là dòng WARN: người kiểm xem đó là icon của một ứng dụng chỉ chạy trên một máy, hay một thứ bị thiếu | tự động |
| P2 | Cùng thứ tự các thứ trên thanh; cùng icon (trừ ứng dụng đang chạy khác nhau trên hai máy) | mắt |
| P3 | Một luật sửa ở bản này thì cùng lần kiểm ở bản kia | mắt |
| P4 | Mọi chỗ Xfce khác Cinnamon là FAIL, trừ chỗ nằm trong "Ngoại lệ đã duyệt" dưới đây (hiện không có). Chỗ đã ghi ở `docs/system-design.md` mục 5 (G1, G2..., X1, X2...) vẫn là FAIL: báo cáo ghi mã việc của nó. Không ẩn một lựa chọn hay ô chọn kiểu trên Xfce để hết khác (`tests/test_parity.py`) | mắt và tự động |
| P5 | Trang CaramOS Looks trên Xfce có đủ mọi phần, mọi kiểu, mọi lựa chọn và mọi giá trị như trên Cinnamon; lời tóm tắt của kiểu chọn nhanh như nhau | tự động (`tests/test_parity.py`) và mắt |

## H. Bộ nhớ và CPU (chờ chủ dự án duyệt)

Ba con số dưới đây là đề xuất, chủ dự án chọn số. Đo bằng `tools/qa/perf.sh` và `tools/qa/perf.py` (`docs/qa.md`
mục 3b), trên một máy ảo mỗi bản, cùng RAM, cùng độ phân giải cho mọi kiểu. RAM là MemTotal − MemAvailable, số mà
Task Manager hiện. Không cộng PSS của các chương trình thay cho số này: thư viện dùng chung làm tổng PSS sai. Mỗi kiểu
khởi động lại máy 3 lần, chờ 180 s sau khi đăng nhập, lấy trung vị. CaramOS cổ điển là thước đo: nó không mang theme,
icon hay font nào của CaramOS Looks.

| Mã | Tiêu chí | Đo |
|---|---|---|
| H1 | Sau khi khởi động lại, mỗi kiểu dùng không quá CaramOS cổ điển + 40 MiB RAM, trên cùng bản | tự động (`perf.py --ram`) |
| H2 | Máy nghỉ (180 s sau khi đăng nhập, không mở cửa sổ nào) bận không quá 1 % CPU trong 60 s. Không chương trình nào bận từ 1 % một CPU trở lên (dòng "busy at rest") | tự động (`perf.py --cpu`) |
| H3 | Thử lần lượt mọi kiểu trong một phiên rồi quay về kiểu đầu: máy dùng không quá kiểu đó sau khi khởi động lại + 40 MiB trên Xfce, + 120 MiB trên Cinnamon (`perf.py --switch 120`). Cinnamon cao hơn vì chính tiến trình `cinnamon` giữ thêm khoảng 6 MiB mỗi lần đổi kiểu, phần này CaramOS Looks không gỡ được; đăng xuất là hết | tự động (`perf.sh` với `QA_SWITCH=1`, `perf.py --switch`) |

Số đo khi viết các dòng này nằm trong PR thêm chúng. Không đo bằng System Monitor hay Task Manager: cửa sổ đó tự vẽ lại
mỗi giây, máy Cinnamon bận 12–21 % chỉ vì nó.

## Ngoại lệ đã duyệt

Chỗ Xfce được phép khác Cinnamon. Chỉ chủ dự án thêm một dòng, kèm ngày và lý do; dòng nào ở đây cũng phải có trong
`APPROVED` của `tests/test_parity.py`. Hiện không có ngoại lệ nào.

| Chỗ | Chủ dự án duyệt (ngày, lý do) |
|---|---|

## Báo cáo

Bảng FAIL trước (mã, thành phần, bản, kiểu, sáng hay tối, số đo, ảnh cắt), rồi những gì đã sửa, rồi những ô của ma
trận chưa kiểm và vì sao. Không viết "đã kiểm, đúng" cho phần chưa cắt ảnh và đo.
