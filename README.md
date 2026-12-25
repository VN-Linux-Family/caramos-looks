# caramos-looks

Kiểu giao diện của [CaramOS](https://github.com/VN-Linux-Family/CaramOS) và ứng dụng **CaramOS Looks**.

Mỗi phần của màn hình là một module riêng: thanh tác vụ, thanh trên, nút Start, menu Start, Control Center, ô "Hôm nay", đồng hồ, cửa sổ, icon, con trỏ chuột, hình nền, trình quản lý tệp. Mỗi phần chọn một module, rồi chỉnh tùy chọn của module đó.

Kiểu chọn nhanh (macOS, Windows, Unity xưa...) chỉ chọn sẵn module cho mọi phần. Chọn xong vẫn đổi từng phần được. Ví dụ giữ thanh tác vụ kiểu Windows mà vẫn bật thanh trên.

CaramOS Looks chạy trên cả hai bản CaramOS, Cinnamon và Xfce. Nó đi kèm CaramOS từ bản 1.6.0, qua gói `caramos-ota`.

## Trong repo có gì

| Thư mục | Nội dung |
|---|---|
| `look/engine.py` | Đọc module và kiểu chọn nhanh, dựng stylesheet và bố cục panel |
| `look/apply.py` | Đổi phiên Cinnamon sang bố cục đó: panel, applet, theme, icon, con trỏ, hình nền |
| `look/xfce.py`, `look/session.py` | Bản Xfce: ghi bố cục vào xfconf của Xfce, và việc lúc mở phiên Xfce |
| `look/customize.py` | Ứng dụng CaramOS Looks (GTK 4, libadwaita). Mọi màn hình dựng từ `module.json` |
| `look/firstrun.py` | Câu hỏi "Bạn quen dùng máy nào?" ở lần đăng nhập đầu của tài khoản mới |
| `look/download.py` | Tải bộ icon, theme, con trỏ, hình nền còn thiếu từ bản phát hành, sau khi kiểm chữ ký |
| `look/motion.py` | Hiệu ứng chuyển động: máy yếu tự giảm hiệu ứng |
| `look/modules/<phần>/<mã>/` | Các module |
| `look/presets/` | Kiểu chọn nhanh |
| `look/launchpad.js`, `look/winstart.js` | Bảng ứng dụng toàn màn hình và menu Start kiểu Windows 11, chạy trong Cinnamenu |
| `look/appmenu.js` | Menu chuột phải vào ứng dụng của hai kiểu trên: "Đưa ra màn hình nền", "Gỡ cài đặt" |
| `look/caramos-today/` | Applet "Hôm nay" (ngày dương, ngày âm) ở đầu trái thanh tác vụ |
| `look/cc-tahoe/` | Hình kính cho Control Center kiểu macOS |
| `look/extension/` | Extension Cinnamon nạp stylesheet của các module |
| `applets/` | Applet cài vào thư mục applet của Cinnamon (tên ứng dụng trên thanh trên) |
| `look/xlet-names.json` | Tên và mô tả tiếng Việt của các applet và extension trên. `metadata.json` ghi tiếng Anh; mỗi lần áp kiểu, CaramOS Looks ghi bản tiếng Việt vào `~/.local/share/locale/vi`, chỗ Cinnamon tìm |
| `assets/` | Logo khế, ảnh gốc của logo nút Start, hình nền |
| `tools/build.py` | Dựng thư mục cài `dist/look` |
| `catalog/` | Các bộ theme, icon, con trỏ lấy từ fork: fork nào, commit nào, giấy phép, tên dựng ra |
| `tools/packs.py` | Dựng các bộ đó vào `dist/packs` |
| `tools/release.py` | Nén từng bộ và ghi `manifest.json` cho một bản phát hành |
| `keys/` | Khoá công khai CaramOS Looks release, để kiểm `manifest.json` |
| `tools/strip_logos.py` | Tìm và gỡ logo Apple, Windows trong một bộ icon (đã dùng cho các fork) |
| `schema/look-1.json` | JSON Schema của `look.json` trong tệp `.caramos-look`, do `tools/schema.py` dựng từ các module |
| `tests/` | Kiểm tra module, kiểu chọn nhanh, mọi giá trị tùy chọn |
| `docs/design-system.md`, `docs/system-design.md` | Thiết kế: phông, khoảng cách, ô sáng, màu của từng kiểu, và đường đi từ một kiểu tới màn hình Cinnamon và Xfce |
| `docs/acceptance.md`, `docs/qa.md`, `tools/qa/` | Tiêu chí nghiệm thu và cách kiểm trên hai máy ảo: trỏ chuột vào từng thứ trên thanh, chụp, đo ô sáng, so Cinnamon với Xfce |

## Dựng và kiểm tra

Cần Python 3, Pillow và pytest (`sudo apt install python3-pil python3-pytest`).

```bash
make build   # ra dist/look và dist/applets
make test    # dựng rồi chạy test
make schema  # dựng lại schema/look-1.json sau khi thêm module hay lựa chọn
```

Đổi cách một kiểu vẽ (thanh, khay, menu, màu) thì kiểm theo `docs/qa.md` trên cả Cinnamon và Xfce trước khi gộp.

`schema/look-1.json` mô tả một tệp kiểu đúng: mỗi phần là một module có trong repo, mỗi lựa chọn có giá trị module đó cho phép, cộng trường `award` (đợt thi và giải) để dành cho cuộc thi. Thêm module hay lựa chọn mà quên `make schema` thì `make test` báo. Các trường ngoài cùng của bản 1 giữ nguyên. Module và lựa chọn mới chỉ làm schema dài thêm: CaramOS Looks bản cũ gặp chúng thì bỏ qua và ghi nhật ký. Thêm hay đổi nghĩa một trường ngoài cùng thì sang `schema` 2, và CaramOS Looks phải đọc được cả bản 1.

`caramos-customize --page TÊN` mở thẳng một trang: `presets` (Chọn nhanh), tên một phần (`taskbar`, `start-button`, `start-menu`, `control-center`, `topbar`, `today`, `clock`, `icons`, `windows`, `wallpaper`, `cursor`, `files`) hoặc `machine` (Mọi tài khoản). CaramOS Looks đang mở thì cửa sổ đó chuyển sang trang ấy. Trên Xfce không có trang của phần Xfce không dùng.

## Thử trên máy CaramOS

```bash
make build
cp -r dist/look ~/caramos-look
cp -r dist/applets/* ~/.local/share/cinnamon/applets/
python3 ~/caramos-look/customize.py                  # mở CaramOS Looks
python3 ~/caramos-look/engine.py preset mac-light    # hoặc đổi thẳng
python3 ~/caramos-look/engine.py preset caramos      # trả về giao diện CaramOS
```

Lần đổi đầu tiên lưu cài đặt riêng của bạn vào `~/.local/share/caramos/look/orig.json`. Kiểu `caramos` đặt lại đúng các cài đặt đó.

Mỗi lần đổi, kiểu đang dùng được cất vào `~/.config/caramos/look/history` (10 lần gần nhất). Nút Hoàn tác ở đầu cột bên trái, hay `python3 ~/caramos-look/engine.py undo`, lùi lại từng lần một.

Khi đổi kiểu chọn nhanh, hay đổi gì làm thanh tác vụ, thanh trên đổi chỗ, CaramOS Looks hỏi "Giữ giao diện này?" trong 15 giây. Không bấm Giữ thì nó quay lại kiểu trước. Lỡ đóng CaramOS Looks hay Cinnamon khởi động lại lúc đang hỏi thì vẫn quay lại: CaramOS Looks để dấu `~/.config/caramos/look/pending`, và extension thấy dấu đó khi Cinnamon chạy thì gọi `engine.py undo --pending`. Trên Xfce, `session.py` làm việc đó lúc mở phiên.

**Lần đăng nhập đầu của tài khoản mới**, `caramos-customize --first-run` hỏi "Bạn quen dùng máy nào?": ba thẻ CaramOS, Windows, macOS (ảnh chụp thật trong `assets/previews`, sáng và tối) và nút Sáng, Tối. Bấm thẻ là máy đổi ngay; bấm thẻ khác lúc đang đổi thì đổi tiếp sang thẻ đó. CaramOS tối lấy bộ tối của kiểu CaramOS trong styles của Cinnamon, như nút Chế độ tối của Control Center. Màn chỉ hiện khi có dấu `~/.config/caramos/look/first-run` (CaramOS đặt trong `/etc/skel`, nên tài khoản có từ trước không thấy), chưa dùng kiểu nào, và máy không có kiểu cho mọi tài khoản (`/etc/caramos/look/system.json`, có tệp này thì dấu bị xoá). Xong, Để sau hay đóng cửa sổ thì xoá dấu. Lúc màn mở, `$XDG_RUNTIME_DIR/caramos-look-first-run` ghi số tiến trình để màn chọn ứng dụng của App Center và cửa sổ Kiểm tra driver chờ, mỗi lúc chỉ một cửa sổ. Máy chưa vào mạng thì kiểu Windows và macOS vẫn đổi thanh tác vụ, menu Start và nút cửa sổ; phần cần tải (theme cửa sổ, bộ icon, con trỏ chuột, hình nền) tạm giữ của CaramOS (`engine.py preset ID --partial`). Màn chọn nói rõ phần nào còn thiếu và chờ bấm Xong. `active.json` ghi các phần đó trong `missing`; lần sau mở CaramOS Looks thì nút Áp dụng sáng sẵn, kèm câu "Kiểu này còn thiếu …". Bấm Áp dụng lúc có mạng thì tải và đủ kiểu; vẫn chưa có mạng thì báo lỗi, không đổi gì. Đổi sáng tối ở Control Center, Hoàn tác hay sửa thanh hỏng cũng áp phần có sẵn khi không tải được.

Menu ở đầu cột bên trái (nút ba chấm) có:

- **Lưu kiểu hiện tại thành tệp…**: ghi kiểu đang chọn trong cửa sổ ra tệp `.caramos-look`. Tệp là zip chỉ có `look.json` (tên kiểu, sáng hay tối, từng phần và lựa chọn, ứng dụng ghim), không có tên máy, tên người dùng hay đường dẫn. `python3 ~/caramos-look/engine.py export TỆP` ghi kiểu đang dùng.
- **Mở tệp kiểu…**: đưa kiểu trong tệp vào cửa sổ, chưa áp; bấm Áp dụng thì mới đổi. Cũng mở được bằng `caramos-customize TỆP` hay nhấp đúp tệp. Tệp lấy từ ai cũng được, nên CaramOS Looks kiểm từng thứ (`engine.read_look_file`): tối đa 20 MB, không có tệp nào khác ngoài `look.json`, phần và lựa chọn phải có trên máy, giá trị lạ về giá trị của module. Phần máy chưa có (bộ icon lạ, ảnh nền riêng của người gửi) thì lấy phần của kiểu, và cửa sổ báo phần nào. Trường hay lựa chọn CaramOS Looks không biết (của bản mới hơn, của tệp tự viết) thì bỏ qua và ghi một dòng `look-file: left out …` vào nhật ký.
- **Về mặc định CaramOS**: áp kiểu CaramOS ngay, có hỏi "Giữ giao diện này?" như mọi lần đổi lớn.
- **Giới thiệu và ghi công**: phiên bản, mã nguồn, và các bộ trong `catalog/` (tác giả, giấy phép, link bản gốc; `make build` ghi chúng vào `credits.json`).

**Mọi tài khoản** (dòng cuối cột trái) dành cho phòng máy và văn phòng: đặt giao diện đang dùng cho mọi tài khoản trên máy, có khoá hoặc không. Mỗi việc ở đây hỏi mật khẩu quản trị, qua `pkexec` và helper của CaramOS (`engine.py system set [--lock]` hay `system clear`, chạy bằng root). Helper kiểm kiểu như kiểm một tệp `.caramos-look`, cài các bộ của kiểu vào `/usr/share/icons`, `/usr/share/themes` và `/usr/share/caramos/look` cho mọi tài khoản dùng chung (không vào `/usr/local/share`, vì con trỏ chỉ được tìm trong `/usr/share/icons`), rồi ghi `/etc/caramos/look/system.json` (và `lock`).

- Mỗi lần đăng nhập, sau khi Cinnamon hay Xfce lên, CaramOS chạy `engine.py system login`. Không có `system.json` thì chỉ tốn một lần kiểm tệp trong shell. Có thì tài khoản nhận kiểu này một lần, lần đầu đăng nhập sau khi kiểu được đặt hay đổi. Tài khoản mới nhận ngay và không bị hỏi "Bạn quen dùng máy nào?".
- Có khoá: tài khoản không phải quản trị mở CaramOS Looks thấy "Quản trị đã đặt chung một giao diện cho mọi tài khoản" và không áp dụng được. Trang Mọi tài khoản không có dòng đó: ở đây nhập mật khẩu quản trị thì vẫn đổi hay bỏ đặt được. Đổi ở chỗ khác (Cài đặt của Cinnamon, Control Center) thì lần đăng nhập sau kiểu cũ trở lại. Tài khoản quản trị vẫn tự đổi được.
- Bỏ đặt: mỗi tài khoản giữ giao diện đang có và tự đổi được; các bộ đã cài vẫn để lại.

**Logo nút Start** (module `start-button/khe`). Khế động, Khế màu, Khế một màu, Khế viền, các logo kính và vuông, và Ảnh của bạn.

- Khế động: khế màu, rê chuột vào hay bấm thì xoay 72 độ và phóng 1,08 lần rồi về (300 ms). Khế có 5 cánh nên lúc dừng trông như cũ. Extension `caramos-look@caramos` làm việc này khi có dấu `~/.config/caramos/look/start-spin`. Tài khoản chưa dùng CaramOS Looks thì khế xoay khi nút Start đang là logo CaramOS (`/usr/share/pixmaps/caramos-logo.png`). Cinnamon tắt hiệu ứng (mức Tắt) thì khế đứng yên.
- Khế một màu và Khế viền: engine chọn bản trắng hay xám đậm theo thanh có nút Start (`engine.start_bar_dark`): màu chữ của thanh trên, không thì màu của thanh, không nữa thì Sáng/Tối. Đổi Sáng/Tối là logo đổi theo.
- Ảnh của bạn (Nâng cao): ảnh PNG hoặc SVG tối đa 1 MB, CaramOS Looks đổi thành PNG tối đa 256 px ở `~/.local/share/caramos/look/logo-custom-<mã>.png`. Mỗi ảnh một tên, vì Cinnamon giữ hình của tên đã hiện. Tệp kiểu mở ở máy khác, hay tài khoản khác, không có ảnh này thì dùng Khế động.
- Kiểu CaramOS và "Như CaramOS" cũng xoay khi logo là logo CaramOS.

**Tự sửa thanh tác vụ.** Khi Cinnamon bật, extension `caramos-look@caramos` đợi 4 giây rồi xem các thanh. Không còn thanh nào, hoặc nút Start hay danh sách cửa sổ không nằm trên thanh nào đang bật (hay applet của chúng không còn trên đĩa): extension gọi `engine.py repair`. Mọi kiểu đều có hai applet này, test kiểm mọi tổ hợp.

- Engine tự quyết lại theo luật của mình (`engine.broken`). Hỏng thật thì nó áp lại kiểu đang dùng và báo "Đã dựng lại thanh tác vụ", có nút Hoàn tác. Khác biệt khác coi là người dùng tự chỉnh, không đụng.
- Hoàn tác đưa các thanh về như trước khi sửa. Sau đó không sửa nữa cho tới lần áp kiểu sau (`repair-off`). Áp lại mà thanh vẫn hỏng cũng vậy, để không sửa mãi.
- Chỉ cho tài khoản đã dùng CaramOS Looks (có `active.json`). Không sửa trong lúc một kiểu đang được áp (`applying` ghi số tiến trình). `engine.py` ghi chỗ của nó vào `~/.config/caramos/look/engine` mỗi lần áp và mỗi lần `refresh`.
- Trên Xfce, `session.py` xem các thanh lúc mở phiên, đọc thẳng tệp xfconf (khoảng 50 ms), và chỉ gọi `engine.py session` khi có thanh hỏng hay một thay đổi còn chờ Giữ. Khi có panel nằm trên một thanh (các ứng dụng ở giữa thanh của kiểu CaramOS và Windows), `session.py` đợi xfce4-panel lên rồi giữ panel đó nổi trên thanh (`xfce.keep_middle_above`), nếu không cú bấm đầu tiên lên thanh sẽ đưa thanh đè lên các ứng dụng. Góc nóng đã chọn cũng do `session.py` bật lại lúc mở phiên. Thanh có dải nền dùng một ảnh rộng bằng màn hình: màn hình đổi độ rộng thì `session.py` làm lại ảnh đó lúc mở phiên, còn trong phiên thì Control Center của xfce4-caramos-plugin gọi `session.py strip-width`.
- Máy CaramOS Cinnamon cài thêm Xfce (`apt install xfce4`) thì không có thanh tác vụ của CaramOS bản Xfce, và số của từng plugin ở đó là của Linux Mint. Trong phiên Xfce ấy, CaramOS Looks không đổi gì (`engine.xfce_beside`): các lệnh đổi giao diện của `engine.py` trả mã 10, lần đăng nhập đầu không hỏi chọn giao diện, và mở CaramOS Looks thì có cửa sổ nói lý do. Kiểu đang dùng, dấu `first-run` và câu hỏi còn chờ được giữ lại cho phiên Cinnamon. CaramOS 1.6.0 từng xếp kiểu của mình lên thanh đó, làm mất nút Start, khay và đồng hồ: lần đăng nhập Xfce sau, `engine.py refresh` trả thanh gốc của Xfce về, một lần, và chỉ khi thanh còn đúng y như kiểu đã ghi. Chỗ này ghi bằng xfconf, qua D-Bus.
- Gỡ hẳn (purge) gói `caramos-settings-xfce` thì tệp thanh tác vụ của tài khoản được cất thành `xfce4-panel.xml.caramos-removed`, và Xfce dùng thanh của Linux Mint. Cài lại CaramOS thì lần đăng nhập sau, trước khi Xfce chạy, `engine.py refresh` trả các tệp đã cất về chỗ cũ (`xfce.put_back_set_aside`). Chưa trả được thì `session.py` dựng lại kiểu đó trong phiên (`xfce.bars_broken`), kể cả icon và con trỏ. Ai đã tự sửa thanh của Mint, hay đã chọn hình nền, icon, con trỏ khác, thì những thứ đó giữ nguyên.

**Hiệu ứng chuyển động** (trang Cửa sổ, `look/motion.py`): Tự động, Đầy đủ, Nhẹ hay Tắt. Mức này thuộc về máy, không thuộc về kiểu: không nằm trong `look.json`, đổi là có tác dụng ngay, không cần bấm Áp dụng.

- Nhẹ bỏ hiệu ứng cửa sổ của Cinnamon (mở, đóng, thu nhỏ, đổi cỡ) và hiệu ứng mở phiên. Tắt dùng công tắc chung của Cinnamon (`desktop-effects-workspace`), tắt cả hiệu ứng mở phiên và hiệu ứng trong ứng dụng GTK. Trên Xfce, Nhẹ cho thanh tự ẩn hiện ra ngay và thông báo tắt ngay; Tắt thêm hiệu ứng GTK.
- Tự động (mặc định) chọn theo máy: không card nào chạy driver đồ hoạ thật (i915, xe, amdgpu, radeon, nouveau, nvidia; máy ảo cũng vậy) thì Tắt; CPU từ 2 luồng trở xuống hay RAM từ 4 GiB trở xuống thì Nhẹ; còn lại Đầy đủ. Luật "máy yếu" này giống `caramos_ota/gtk_renderer.py`, và test của CaramOS giữ hai chỗ bằng nhau.
- Mỗi lần đăng nhập, CaramOS (`caramos-look-login`) so dấu của máy (driver card đồ hoạ, số luồng, RAM) với lần trước, chỉ trong shell. Dấu khác thì `motion.py login` chọn lại. Ví dụ: cài driver NVIDIA rồi khởi động lại thì hiệu ứng tự bật lại.
- Chọn tay luôn thắng. `~/.config/caramos/look/motion.json` ghi lựa chọn, mức và từng khoá đã đặt với giá trị. Khoá nào không còn đúng giá trị đó (người dùng đã tự đổi, ví dụ trong Cài đặt hiệu ứng của Cinnamon), hoặc đã khác mặc định từ trước, thì Tự động không đụng. Chọn một mức trong CaramOS Looks thì đặt lại mọi khoá theo mức đó. Về mặc định CaramOS đưa mức về Tự động.
- Tài khoản có từ trước tính năng này (không có dấu `first-run`), trên Cinnamon, ngoài phòng máy: lần đầu mức hạ xuống thì có đúng một thông báo, với nút Bật lại hiệu ứng, và Để vậy hay Kiểm tra driver. Tài khoản mới và phiên chạy thử thì áp, không báo.

## Trong CaramOS

Gói `caramos-ota` mang CaramOS Looks tới máy người dùng. `tools/sync-customize.sh <tag>` trong repo CaramOS dựng repo này ở một tag rồi chép `dist/look` vào `/usr/share/caramos-ota/customize` (lệnh `caramos-customize`). Gói cũng chép applet `caramos-appname@caramos` và extension `caramos-look@caramos` vào chỗ của Cinnamon cho mọi người. Sửa CaramOS Looks ở repo này, đừng sửa bản chép trong CaramOS.

Một số kiểu chạy bản chép đã vá của applet hệ thống trong `~/.local/share/cinnamon/applets`: thanh tác vụ, menu Start, Control Center và ô Hôm nay. Bản chép đè lên applet của hệ thống. Vì vậy, khi một bản cập nhật đổi các applet đó hoặc đổi CaramOS Looks, `caramos-ota` đánh dấu lại. Lần đăng nhập sau, trước khi Cinnamon chạy, nó gọi `engine.py refresh`. Lệnh này làm lại các bản chép và stylesheet từ mã mới, với đúng lựa chọn cũ. Bản vá nào không còn khớp thì bản chép đó bị bỏ, và applet gốc chạy thay. Ngoài hai chỗ nêu ở hai đoạn dưới và việc trả thanh gốc cho Xfce cài thêm trên CaramOS Cinnamon (nêu ở trên), lệnh chỉ đọc và ghi file, không hỏi xfconfd hay chương trình nào qua D-Bus: lúc đó phiên chưa xong biến môi trường, và một xfconfd bật lên sớm như vậy không thấy cấu hình thanh tác vụ của CaramOS Xfce, khiến thanh tác vụ tự xóa hết các ô của nó.

Gỡ hẳn (purge) gói `caramos-settings-cinnamon` thì các giá trị dconf trỏ tới đồ của CaramOS được cất vào `~/.config/dconf/user.caramos-removed`, để Cinnamon mở bằng màn hình của Linux Mint. Cài lại thì `engine.py refresh` trả chúng về trước khi Cinnamon chạy (`apply.put_back_set_aside`), bằng `dconf load`. Trên Cinnamon, lệnh này chỉ ghi qua D-Bus ở đây và ở chỗ chữa chiều cao thanh ngay dưới. Thứ gì người dùng đã đặt từ lúc đó thì giữ nguyên. Riêng những gì Cinnamon tự ghi ở lần đăng nhập đầu, như thanh mặc định của Mint, thì không tính là người dùng đặt.

Ai đã chọn kiểu macOS khi máy còn ở CaramOS 1.6.0 thì Dock có thể vẫn khuất một phần dưới mép màn hình, vì Cinnamon đã ghi chiều cao mặc định của nó đè lên chiều cao của kiểu. `engine.py refresh` đặt lại chiều cao và chế độ tự ẩn đúng của kiểu (`engine.heights_again`), mỗi tài khoản một lần, rồi ghi dấu `~/.local/share/caramos/look/bar-heights-seen`. Lệnh chỉ sửa khi cả chiều cao lẫn chế độ tự ẩn đều đúng y những gì Cinnamon tự ghi. Người dùng tự đặt khác đi thì giữ nguyên.

Control Center của CaramOS biết kiểu đang dùng. Nút Chế độ tối gọi `engine.py variant dark` (hay `light`), nên cả theme, icon, con trỏ và hình nền đổi theo nửa tối hay sáng của kiểu đó, và Hoàn tác lùi lại được. Lệnh trả mã 5 khi đang dùng giao diện CaramOS gốc, vì giao diện đó vẫn đổi sáng tối theo cách cũ của Control Center.

Thanh tác vụ Dải liền và Đảo CaramOS có lựa chọn Vị trí ứng dụng: Ở giữa hay Cạnh nút Start. Trước đây Control Center có ô Thanh tác vụ để đổi việc này (ticket H-1181). Ô đó đã bỏ, chỗ của nó giờ là ô mở CaramOS Looks. Khi giao diện CaramOS gốc đã để ứng dụng cạnh nút Start, CaramOS Looks mở ra cũng chọn sẵn Cạnh nút Start. Trên Xfce, xfce4-panel không có vùng giữa: Dải liền đẩy các vùng ra bằng hai vách giãn, nên "Ở giữa" là giữa phần trống bên trái khay, lệch về trái chừng nửa bề ngang khay (`engine.xfce_layout`). Lệnh `engine.py set taskbar.align=left` (hay `center`) đổi lựa chọn đó của kiểu đang dùng, cũng được ghi để Hoàn tác. Lệnh `set` đổi một lựa chọn bất kỳ của kiểu đang dùng, trả mã 6 khi phần đang dùng không có lựa chọn đó hay không nhận giá trị đó.

Kiểu đã chỉnh tay khi đổi sáng tối thì lấy các phần của cặp kia, rồi giữ lại những gì người dùng đã đổi. Ví dụ kiểu Windows đã dời thanh tác vụ sang trái: sang tối thì thanh vẫn ở trái, còn hình nền thành Hoa khế tối, trừ khi người dùng đã chọn hình khác. Màu của thanh (Dải liền, Dock, Thanh dọc Unity, Thanh trên) có "Theo kiểu", năm màu sẵn (Xanh lá, Cam, Xanh dương, Hồng, Xám) và "Màu khác…". Năm màu đi theo tông của thanh: thanh sáng lấy màu nhạt vì theme viết chữ tối lên đó, thanh tối lấy màu đậm. Mỗi màu có một cặp nhạt và đậm, nên đổi sáng tối thì thanh giữ màu đã chọn ở tông kia (`engine.SWATCHES`); màu tự chọn thì về màu của kiểu. Màu nhấn của người dùng được giữ: nếu để "Theo theme" (mặc định), Control Center lấy màu của phần Control Center trong kiểu (`accent` trong `module.json`, kiểu Windows và macOS là xanh dương). Cửa sổ CaramOS Looks đang mở thì tự hiện kiểu mới khi Control Center đổi. Nếu người dùng đang có thay đổi chưa áp dụng, cửa sổ giữ nguyên các thay đổi đó.

"Khoảng cách giữa icon" (Nâng cao, Dải liền và Dock) là bề ngang thêm của mỗi nút ứng dụng, ngoài icon, mặc định 16 px như trước. Thanh tác vụ của Cinnamon tự đặt padding nút về 0 và tính bề ngang nút trong JavaScript (icon + 16 px), nên CSS không đổi được. Bản chép của thanh tác vụ lấy bề ngang từ thuộc tính `-caramos-gap` trong CSS của kiểu (`apply.GWL_GAP`); kiểu không đặt thuộc tính này thì vẫn 16 px. Trên Xfce, mục này đổi padding nút của docklike. Thanh dọc Unity cũng có mục này, mặc định 10 px: khoảng trống nằm trên và dưới ô vuông. Ở thanh dọc, Cinnamon để yên padding của nút, nên padding CSS là đủ; các ô SVG cao `icon + gap`, hình vẽ cho khe 10 px được dời vào giữa. Trên Xfce là viền trong suốt của nút docklike.

"Vị trí" của Dải liền: Dưới (như trước) hay Trên. Cinnamon mỗi cạnh chỉ có một panel, nên thanh ở trên thì thay Thanh trên: `engine.resolve` đặt Thanh trên thành "Không có" và cất Thanh trên cũ vào khóa `under` của nó (cả trong `active.json`), để nó quay lại khi thanh về dưới, cả sau khi đổi sáng tối. Tệp `.caramos-look` không mang khóa này. Đang để thanh ở trên mà chọn một Thanh trên thì thanh về dưới. Đổi vị trí thanh cũng hỏi "Giữ giao diện này?". Ở trên, đường kẻ và góc bo chuyển xuống cạnh dưới của thanh, dấu ứng dụng đang mở nằm phía mép màn hình, cách tâm icon đúng như khi ở dưới. Menu Start kiểu Windows 11 (`winstart.js`) treo dưới thanh và trượt xuống. Xfce đặt panel ở cạnh trên (`p=11`) và chỉnh `indicatorOrientation` của docklike thành 3 (trên).

"Phông chữ" và "Cỡ chữ" (Nâng cao của Cửa sổ, kiểu nào cũng có) mặc định "Như trong cài đặt": kiểu không đụng phông, ai đã tăng cỡ chữ trong Cài đặt thì giữ nguyên. Chọn một phông (Be Vietnam Pro, Noto Sans, Ubuntu Sans, Ubuntu, DejaVu Sans, Liberation Sans, bản nào của CaramOS cũng có) hay một cỡ (9 đến 12) thì đổi phông giao diện, và chữ tiêu đề cửa sổ đổi theo cùng mức (tiêu đề nhỏ hơn 0,5 thì vẫn nhỏ hơn 0,5, đậm thì vẫn đậm). Chỉ chọn phông thì cỡ giữ như của tài khoản, và ngược lại. Phông của tài khoản trước lần chọn đầu nằm trong `~/.local/share/caramos/look/font.json`; chọn lại "Như trong cài đặt" thì phông đó quay về, trừ khi người dùng đã tự đổi phông sau đó. Cinnamon ghi `font-name` của Cinnamon và của GNOME (cho ứng dụng GTK 4), Xfce ghi `/Gtk/FontName` của xsettings và `title_font` của xfwm4.

"Hiện tên cửa sổ" của thanh Dải liền chạy cả trên Xfce. Docklike không có chữ, nên trên Xfce khi bật mục này, CaramOS Looks thay docklike bằng danh sách cửa sổ của chính xfce4-panel (tasklist): mỗi cửa sổ một nút, có tên. Danh sách này không giữ ứng dụng ghim, nên các ứng dụng ghim đứng trước nó, mỗi ứng dụng một nút launcher, giống Quick Launch thời Windows XP. Ghim lấy từ kiểu, hoặc từ ghim của docklike. Docklike vẫn giữ ghim của nó, nên tắt mục này là các nút cũ quay lại. Các plugin này mang số từ 200 (`engine.XFCE_TASKLIST`, `engine.XFCE_QUICK`). CSS gọi chúng theo tên, vì GTK 3 chỉ khớp plugin của thanh theo tên (`#launcher-201`), không theo loại.

Theme cửa sổ, bộ icon, con trỏ (`caramos-mactahoe-*`, `caramos-fluent-*`) và hình nền của các kiểu được CaramOS Looks tự tải từ bản phát hành mới nhất của repo này, lúc áp một kiểu cần đến chúng (xem dưới). Bộ nào đã có thư mục trong `~/.local/share/icons` hay `~/.local/share/themes` thì không tải lại. Muốn thử bộ vừa dựng bằng `make packs`, chép nó vào đó trước.

## Theme, icon và con trỏ

Các bộ này là của tác giả gốc. Repo này không chứa chúng, chỉ ghi cách dựng trong `catalog/<mã>.json`:

| Mã | Fork | Tác giả | Giấy phép | Dựng ra |
|---|---|---|---|---|
| `mactahoe-icons` | [VN-Linux-Family/MacTahoe-icon-theme](https://github.com/VN-Linux-Family/MacTahoe-icon-theme) | vinceliuice | GPL-3.0 | `caramos-mactahoe`, `-light`, `-dark`, `-cursors` |
| `mactahoe-gtk` | [VN-Linux-Family/MacTahoe-gtk-theme](https://github.com/VN-Linux-Family/MacTahoe-gtk-theme) | vinceliuice | MIT | `caramos-mactahoe-light`, `-dark` |
| `fluent-icons` | [VN-Linux-Family/Fluent-icon-theme](https://github.com/VN-Linux-Family/Fluent-icon-theme) | vinceliuice | GPL-3.0 | `caramos-fluent`, `-dark`, `-cursors` |
| `fluent-gtk` | [VN-Linux-Family/Fluent-gtk-theme](https://github.com/VN-Linux-Family/Fluent-gtk-theme) | vinceliuice | GPL-3.0 | `caramos-fluent-round-light`, `-dark` |

Mỗi fork có nhánh `caramos`. Ở hai fork icon, nhánh này đã gỡ logo Apple, logo Windows, icon Finder và App Store (`tools/strip_logos.py`). Hai fork theme cửa sổ thì nhánh `caramos` vẫn giống hệt bản gốc: `tools/packs.py` bỏ phần GNOME Shell, Unity và Plank, vì Cinnamon không dùng tới. Phần GNOME Shell của MacTahoe có logo Apple. Muốn sửa một bộ thì sửa trong fork, mở PR vào nhánh `caramos` của fork đó, rồi đổi `commit` trong catalog.

```bash
make packs   # ra dist/packs/icons và dist/packs/themes
cp -r dist/packs/icons/* ~/.local/share/icons/
cp -r dist/packs/themes/* ~/.local/share/themes/
```

`tools/packs.py` tải tarball của đúng commit đó (lưu đệm ở `~/.cache/caramos-looks`). Nó chỉ chép file, không chạy script nào của fork. Mọi tên dựng ra đều bắt đầu bằng `caramos-`, nên bộ mà người dùng tự cài không bị đụng tới. Cuối bước dựng còn soát logo một lần nữa: sót logo nào là dừng.

Trong mỗi bộ icon, `start-here` và `distributor-logo` là link tới logo CaramOS của chính bộ đó: hình tròn trong Fluent, hình vuông bo góc trong MacTahoe. Nhờ vậy menu và Thông tin hệ thống không mượn logo của bộ khác. Mỗi bộ dựng ra đều có tệp `CREDITS` (bản gốc, fork, commit, tác giả, giấy phép, CaramOS đã đổi gì) và tệp giấy phép của fork.

### Phát hành các bộ

Máy CaramOS không tự dựng các bộ này: CaramOS Looks tải chúng từ bản phát hành mới nhất trên GitHub. Đẩy một tag `vX.Y.Z` thì workflow `Release` làm hết các bước sau:

1. Chạy test.
2. Dựng các bộ bằng `make packs`.
3. Chạy `tools/release.py`: nén mỗi bộ thành một tệp `<icons|themes>-<tên>.tar.xz`, nén hình nền (`dist/wallpapers`, do `make build` làm) thành `wallpapers-caramos-wallpapers.tar.xz`, và ghi `manifest.json`. Với mỗi bộ, `manifest.json` ghi SHA-256, cỡ khi tải, cỡ khi cài, bộ nó cần kèm (`needs`) và nguồn gốc.
4. Ký `manifest.json` bằng khoá CaramOS Looks release (secret `LOOKS_SIGNING_KEY`) thành `manifest.json.sig`, rồi kiểm lại chữ ký bằng `keys/caramos-looks-release.asc` trước khi đăng.

CaramOS Looks kiểm `manifest.json.sig` bằng khoá công khai đó, rồi chỉ tải những bộ mà kiểu đã chọn cần. Bộ nào sai SHA-256 thì không được cài. Trước khi tải, CaramOS Looks cho biết cỡ tải ("Tải 5,0 MB") trên thẻ bộ icon và con trỏ, dòng kiểu cửa sổ, dòng kiểu ở Chọn nhanh, và cạnh nút Áp dụng. Con số lấy từ `manifest.json`; bản đã kiểm gần nhất nằm ở `~/.cache/caramos/look` và được kiểm lại chữ ký mỗi lần đọc, nên mở CaramOS Looks lúc không có mạng vẫn có số. Không vào được bản phát hành thì các chỗ đó báo "Cần mạng để tải".

Mục "Bộ đã tải về…" trong menu liệt kê các bộ CaramOS Looks đã tải cho tài khoản, mỗi phần của một kiểu một dòng (Icon · Kiểu macOS, Con trỏ chuột · Kiểu macOS…), kèm cỡ trên đĩa. Bộ có bản mới trong bản phát hành (SHA-256 trong `.caramos-set` khác `manifest.json`) có nút Cập nhật; bộ không thuộc kiểu đang dùng hay đang chọn có nút Xoá, và bộ mà phần khác còn cần thì giữ lại. Bộ của kiểu đang dùng tự cập nhật mỗi lần mở CaramOS Looks; bản mới hiện đủ từ lần đăng nhập sau. Bộ cài cho mọi tài khoản (`/usr/share`) không nằm trong danh sách này: lần kiểm tra hằng ngày của CaramOS chạy `engine.py system sets` (quyền root), lệnh này tải lại bộ `caramos-*` nào có bản mới và không bao giờ đụng bộ mặc định của CaramOS. Máy không có bộ chung nào thì lệnh không cần mạng.

Hình nền không nằm trong `look/` nữa, để gói `caramos-ota` (mang CaramOS Looks tới máy người dùng) không nặng thêm 4 MB ở mỗi bản cập nhật. `look/Hình nền giao diện` chỉ giữ ảnh nhỏ cho ô chọn. Lần đầu một kiểu dùng hình nền của bộ, CaramOS Looks tải cả bộ (ảnh đầy đủ và ảnh mờ cho Launchpad) về `~/.local/share/caramos/look/caramos-wallpapers`.

Ô "Ảnh khác…" ở cuối trang Hình nền cho chọn một ảnh JPG hay PNG của người dùng, mở sẵn thư mục Ảnh. CaramOS Looks dùng ảnh ở đúng chỗ của nó, như Cài đặt hệ thống > Hình nền, và chỉ ghi đường dẫn vào `active.json`. Đường dẫn đó không đi vào tệp `.caramos-look`: mở tệp ra thì máy khác thấy hình nền của kiểu. Ảnh bị xóa, bị chuyển chỗ hay nằm trên USB đã rút thì CaramOS Looks báo, hiện hình nền của kiểu, và bật Áp dụng.

Mỗi tệp nén chỉ có một thư mục trên cùng, mang tên bộ. Chủ sở hữu là root, quyền 0644/0755, thời gian 0, nên dựng lại từ cùng commit cho ra đúng từng byte. Link chỉ được trỏ trong chính bộ đó, hoặc vào bộ cùng mục catalog mà nó ghi trong `needs` (ví dụ `caramos-mactahoe-light` mượn thư mục của `caramos-mactahoe`). Link trỏ chỗ khác thì dừng phát hành.

```bash
make packs
make release VERSION=0.1.0   # ra dist/release và dist/release-notes.md, chưa ký
```

## Viết một module

Một module là một thư mục `look/modules/<phần>/<mã>/` có `module.json`:

```json
{
  "schema": 1,
  "slot": "taskbar",
  "id": "dock",
  "name": {"vi": "Dock", "en": "Dock"},
  "description": {"vi": "Dock nổi ở giữa đáy màn hình", "en": "A dock floating at the bottom middle of the screen"},
  "options": [
    {"key": "icon", "type": "int", "label": {"vi": "Cỡ icon", "en": "Icon size"}, "default": 48, "min": 32, "max": 64,
     "step": 4, "unit": "px"},
    {"key": "glass", "type": "choice", "label": {"vi": "Nhấn góc (viền kính 3D)", "en": "Corner highlight (3D glass edge)"},
     "default": "soft", "choices": [{"value": "none", "label": {"vi": "Không", "en": "None"}},
                                    {"value": "soft", "label": {"vi": "Nhẹ", "en": "Soft"}}]}
  ],
  "css": "style.css"
}
```

- Mọi chữ hiện ra đều có `vi` và `en`. CaramOS Looks nói tiếng Việt khi phiên làm việc là tiếng Việt, tiếng Anh với mọi ngôn ngữ khác (bản Xfce của CaramOS cài sẵn tiếng Anh). Chữ trong mã viết tiếng Việt trong `tr("...")`, bản tiếng Anh nằm ở `look/en.json`; chữ trong JavaScript là `tr('tiếng Việt', 'English')`. `tests/test_words.py` đỏ khi có chữ chưa có tiếng Anh.
- Kiểu tùy chọn: `int`, `switch`, `choice`, `color`, `image` (chọn tệp trong `folder`), `file`. `"advanced": true` đưa tùy chọn vào mục nâng cao.
- `default` có thể là `{"light": ..., "dark": ...}`.
- `css` (stylesheet Cinnamon) và `gtk` (CSS GTK 3 cho tệp `~/.config/gtk-3.0/gtk.css`) là mẫu. Mọi tệp `*.in` khác trong thư mục cũng là mẫu, dựng ra cạnh stylesheet (`@ASSETS@`).
- Phần thanh tác vụ và thanh trên có `layout` (applet ở trái, giữa, phải, theo tên trong `ITEMS` của `engine.py`) và `panel` (chiều cao, cỡ icon từng vùng).
- Module cửa sổ có `set` (theme, phông) và `palette` (màu dùng chung cho mọi mẫu).

Cú pháp mẫu:

- `@tên@`: giá trị tùy chọn, màu trong `palette`, hoặc `ASSETS`, `THEMEDIR`, `VARIANT`.
- `@{ biểu thức }@`: số, chuỗi, `+ - * / // %`, so sánh, `and`/`or`/`not`, `x if c else y`, `rgba(màu, độ trong)`, `min`, `max`, `round`, `int`.
- Dòng `/*@if biểu thức@*/`, `/*@else@*/`, `/*@end@*/` giữ hoặc bỏ các dòng ở giữa.

Test dựng mọi module với mọi giá trị của từng tùy chọn, ở cả sáng và tối. Mẫu nào còn sót `@...@` hoặc vẽ ra SVG hỏng thì test đỏ.

## Không đưa vào repo

Logo Apple, logo Windows, icon Finder, icon App Store, phông SF và Segoe. Kiểu giao diện chỉ giống cách bố trí. Logo trên nút Start luôn là khế của CaramOS. Test có danh sách tên bị cấm, gặp là đỏ.

## Giấy phép

GPL-3.0, như CaramOS. Logo khế và hình nền thuộc dự án CaramOS, dùng cùng giấy phép.

---

## English

CaramOS looks and the **CaramOS Looks** app. Every part of the desktop (taskbar, top bar, Start button and menu, Control Center, windows, icons, cursor, wallpaper, file manager) is a module with its own `module.json`, stylesheet templates and options. Presets (macOS-like, Windows-like, classic Unity) only pick modules; any part can be changed afterwards.

At a new account's first login, `--first-run` asks "Which computer are you used to?" with CaramOS, Windows and macOS cards and a light/dark switch; a card changes the desktop at once. With no network, a Windows or macOS card still changes the bars, the Start menu and the window buttons, keeps CaramOS's window theme, icons, cursor and wallpaper where their sets are missing (`missing` in active.json), and says so; CaramOS Looks then opens with Apply on. CaramOS puts the mark in /etc/skel, and the first-login windows of the App Center and Driver Check wait while the chooser is open. "All accounts" (Mọi tài khoản) sets the look in use for every account of the computer, locked or not, through pkexec and CaramOS's root helper (`engine.py system set [--lock]`, `system clear`): its sets go to /usr/share for every account, the look to /etc/caramos/look/system.json, and each account gets it once at its next login (`engine.py system login`, from an autostart entry); while locked, accounts that are not admins cannot change it in CaramOS Looks (except on the All accounts page, with an admin's password) and get it back at their next login. The Start logo can turn on hover (Khế động; on Xfce, where Whisker shows a still picture, it is the coloured khế), follow the bar (one colour and outline khế: white on dark bars, dark grey on light ones) or be the person's own picture. When Cinnamon starts, the extension looks at the bars; with no bar, or no Start button or window list on one, `engine.py repair` applies the look in use again and says so, with Hoàn tác. On Xfce `session.py` does it at the start of the session, and also takes back a change still waiting for Keep. Hiệu ứng chuyển động (`look/motion.py`, on the Cửa sổ page) is a level of the computer, not of the look: Tự động picks Tắt without a real graphics driver, Nhẹ with 2 CPU threads or 4 GiB of memory or less, Đầy đủ otherwise; CaramOS's login step runs it again when the machine changes, and keys the user changed are left alone. The menu saves the look to a `.caramos-look` file (a zip holding only `look.json`, nothing about the computer or person) and opens one into the window, checking every part and value and naming the parts not installed; it also goes back to the CaramOS look and lists the credits. Every change keeps the look it replaces (the last 10) for Undo. A new preset, or a change that moves the bars, asks "Keep this look?" for 15 seconds and goes back unless kept, also when the app is closed or Cinnamon restarts meanwhile.

CaramOS Looks speaks Vietnamese in a Vietnamese session and English in any other (CaramOS Xfce installs in English): `look/words.py` picks the language as gettext does; the code's Vietnamese words go through `tr()`, with their English in `look/en.json`, and every `{"vi": ..., "en": ...}` of the look files has both. `tests/test_words.py` fails on a word without its English.

A bar's colour (the Bar, Dock, Unity bar and top bar) offers the look's own, five colours (green, orange, blue, pink, grey) and any other from the colour picker. The five follow the bar's tone: pale on a light bar, where the theme writes dark text, deep on a dark one; each is a pale and deep pair, so light and dark mode keep the colour picked (`engine.SWATCHES`, `with_variant`). The person's accent colour stays: left on "Theo theme" (the default), Control Center takes the accent of the look's Control Center part (`accent` in its `module.json`, blue in the Windows and macOS looks). A CaramOS Looks window that is open shows the new look when Control Center changes it, keeping changes not applied yet.

"Khoảng cách giữa icon" (space between icons; Advanced, on the Bar and the Dock) is how much wider than its icon an app's button is, 16 px by default, as before. Cinnamon's taskbar sets its buttons' padding to none and makes them the icon and 16 px wide in JavaScript, so CSS cannot change it: the taskbar's copy takes the width from the look's `-caramos-gap` (`apply.GWL_GAP`), 16 px without it. On Xfce it is docklike's padding. The Unity bar has it too, 10 px by default, above and below the tiles: Cinnamon leaves a vertical panel's button padding alone, so CSS padding does it, and the tile drawings (`icon + gap` tall) move the 10 px drawing to the middle. On Xfce it is the docklike button's see-through border.

"Vị trí" (position) of the solid bar: bottom, as before, or top. Cinnamon has one panel an edge, so a bar on top takes the top bar's place: `engine.resolve` makes the top bar "none" and keeps the one it replaced in its `under` key (in `active.json` too), back with the bar at the bottom, also after a turn to light or dark. `.caramos-look` files leave the key out. A top bar picked while the bar is on top sends the bar back to the bottom. Moving the bar asks "Keep this look?". On top the line and the rounded corners go to the bar's lower side, and the open-app marks to the screen's side, as far from the icon's middle as at the bottom. The Windows 11 Start menu (`winstart.js`) hangs under the bar and slides down. Xfce puts the panel on the top edge (`p=11`) and docklike's `indicatorOrientation` to 3 (top).

"Phông chữ" and "Cỡ chữ" (font and text size; Advanced, in every window style) are "Như trong cài đặt" (as in the settings) by default: the look leaves the font alone, so someone who made the text bigger in Settings keeps it. A font picked (Be Vietnam Pro, Noto Sans, Ubuntu Sans, Ubuntu, DejaVu Sans, Liberation Sans: every CaramOS edition has them) or a size (9 to 12) changes the interface font, and the window titles move as much (half a point smaller stays so, bold stays bold). A font alone keeps the account's size, and the other way round. The account's font from before the first pick is kept in `~/.local/share/caramos/look/font.json`, and "Như trong cài đặt" puts it back unless the font was changed by hand since. Cinnamon gets Cinnamon's and GNOME's `font-name` (GTK 4 apps), Xfce xsettings' `/Gtk/FontName` and xfwm4's `title_font`.

The Bar's "Hiện tên cửa sổ" (window names) works on Xfce too: docklike shows no names, so xfce4-panel's own window list (tasklist) takes its place, one button per window with its name, and the pins sit before it as launchers, one each, as Quick Launch did on Windows XP (the window list holds no pins). The pins are the look's, or docklike's, which docklike keeps, so turning names off brings its buttons back. These plugins are numbered from 200 (`engine.XFCE_TASKLIST`, `engine.XFCE_QUICK`); the CSS names each one, as GTK 3 matches the panel's plugins by name only (`#launcher-201`), never by kind.

`schema/look-1.json` is the JSON Schema of look.json, made from the modules by `make schema` (the tests fail when it is out of date). CaramOS Looks reads files more loosely: unknown fields and options are left out and logged (`look-file: left out …`), numbers out of range are brought into it. `caramos-customize --page NAME` opens one page (`presets`, a part such as `taskbar` or `wallpaper`, or `machine`), also in a window already open.

The design contract is in Vietnamese in `docs/`: `design-system.md` (fonts, spacing, lit patches, colours per look, and where each value lives on Cinnamon and on Xfce), `system-design.md` (how a look becomes Cinnamon's and Xfce's output, Cinnamon as the reference, the known Xfce limits), `acceptance.md` (measurable criteria) and `qa.md` (the check on two VMs with `tools/qa/`: point at each item on the bars, take the screen, measure the lit patch, compare the two desktops).

`make build` creates `dist/look`, which CaramOS ships in `caramos-ota` as `/usr/share/caramos-ota/customize`; `make test` builds and checks every module, preset and option value. Window themes, icon packs and cursors for the macOS and Windows looks are built by `make packs` from VN-Linux-Family forks (branch `caramos`; logos removed from the icon packs, GNOME Shell parts left out of the themes) at the commits pinned in `catalog/`; the repo holds no copy of them. No Apple or Windows logos, and no SF or Segoe fonts, are ever shipped. Licence: GPL-3.0.
