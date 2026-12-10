# Alienware Control Center for Linux

Ứng dụng GTK 4/libadwaita cho Alienware x17 R1 trên Ubuntu. Dự án đọc cảm biến,
hiển thị trạng thái bốn quạt AWCC và điều khiển thermal profile qua những đường
đã được kiểm chứng trên máy thử nghiệm.

## Trạng thái

### Trạng thái hiện tại (cập nhật 05/11/2026)

- **Cổng điều khiển quạt production**: **VẪN ĐÓNG NGHIÊM NGẶT**. `fan-control-verified.json` không tồn tại; `fan_deployment_reason()` luôn khóa các phiên điều khiển quạt production. Chưa có bản ghi xác nhận an toàn phần cứng end-to-end cho đúng payload đang chạy. Không coi kết quả unit test, build thành công hay fan-boost read-back là kiểm chứng phần cứng.
- **Hệ thống đèn LED AlienFX**:
  - Controller thân máy `187c:0550` (AlienFX API-v4) và bàn phím `0d62:babc` (API-v5).
  - Bàn phím Darfon BABC: Mapping đã có bằng chứng ảnh chụp thực tế (`research/results/keyboard-led-unique-136-2026-10-30.png`) cho 84 LED phím độc lập. Phím Space vật lý được xác nhận không có LED (`null` trong ma trận).
  - Vùng thân máy (Chassis): Vành Stadium phía sau gồm đúng 10 zone vật lý (ID 10–19 theo chiều kim đồng hồ); Logo Alien (ID 1); Nút nguồn (ID 0). Logo Morph đã được xác minh bằng mắt thực tế trên slot RAM tạm `0xFFFF`; các effect Stadium/API-v4 còn cần được xem là khả năng triển khai cho đến khi có bằng chứng phần cứng riêng. Bàn phím và thân máy có stream helper được rào chắn. Xem [AI handoff LED](docs/AI_HANDOFF_LED_2026-10-30.md).
- **Bộ kiểm thử no-write**: Đạt **650 tests, 0 lỗi, 0 skipped** (chạy bằng `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v`). Bộ test hoàn toàn không ghi phần cứng.
- **Phân biệt bằng chứng lịch sử**: Các báo cáo phase ghi ngày trong `docs/` là bằng chứng lịch sử tại từng thời điểm thử nghiệm, không đại diện cho trạng thái hiện tại của máy nếu chưa kiểm tra đọc-chỉ (read-only preflight).

### Lịch sử các đợt thử nghiệm

Có nút tròn **BOOST / MAX SPEED**,ở giữa dưới4 đồng hồ trang Quạt:
gửi mức SMM cao nhất tới4 kênh,không Custom/lặp lệnh/hậu kiểm RPM. BIOS có
thể tự đổi tốc độ lại. **Đã cài helper/desktop,chưa thử ghi phần cứng**;không mở
production manual. Xem [phạm vi và cài đặt](docs/MAX_SPEED_ONCE_2026-10-28.md).

Ngày 28/10: mã nguồn có **chế độ quạt thử nghiệm giới hạn**, mặc định tắt,
chỉ nhận các điểm raw lấy mẫu đạt; raw 0 bị loại ở quạt 3–4. Đã cài desktop,
helper và opt-in root riêng trên máy thử nghiệm. Production vẫn khóa;
không bỏ guard/phục hồi. Đường mới chưa được thử ghi phần cứng.
Bản sửa PPD timeout/trả lỗi đã được sao lưu và cài; source/desktop/helper khớp.
Qua đường validation riêng: quạt1 raw100/150/100, Stop/EOF/mất heartbeat/hết
lease đều đã đạt và phục hồi. Không đổi hash bằng chứng cũ: production và chế
độ thử nghiệm cũ vẫn khóa. Nhánh timeout chưa tái hiện trên phần cứng.
Xem [cài đặt và kiểm chứng mới](docs/PPD_FIX_DEPLOYMENT_2026-10-28.md).
Suite cuối: **504 tests, 0 lỗi, 0 skipped**; suite không ghi phần cứng.
Một lượt hậu kiểm trước đó có1 lỗi focus GTK; chạy riêng và chạy lại suite
đều qua,nguyên nhân lỗi thoáng qua chưa xác định. Giữ nguyên log mọi lượt.
Yêu cầu quét SMM PWM0–225 mới đã dừng tại điểm đầu: PWM0/quạt1 báo0RPM;
đã phục hồi BIOS-auto,903 điểm chưa thử. Xem [kết quả](docs/SMM_PWM_RANGE_2026-10-28.md).
Lần tiếp theo đã ghi/quan sát đủ648 điểm PWM64–225 trên cả4 kênh SMM và
phục hồi84/84 phiên. Tất cả mẫu vẫn báo BIOS-auto/PWM ENODATA,không chứng minh
điều khiển PWM thủ công liên tục. Tổng cả hai lần:648 đạt guard,1 lỗi,255 chưa
thử trong yêu cầu ban đầu. Xem [phạm vi và dữ liệu](docs/SMM_PWM_64_225_2026-10-28.md).
Đã thử riêng `pwmN_enable=1` trên4 quạt:28 mẫu từ~48ms đến4s đều auto2,
chưa giữ được manual. Sau cấp phép riêng,candidate global đã nạp tạm và
thử duy nhất31a3 enable:trảEINVAL22,đã phục hồi driver gốc. Không gửi30a3
disable/ghi tốc độ hoặc mở production. Xem
[kết quả enable31](docs/SMM_GLOBAL_ENABLE31_2026-10-28.md) và
[bối cảnh hai cơ chế](docs/SMM_MANUAL_METHODS_2026-10-28.md).
Follow-up đã thử riêng bản logging31a3 sau cấp phép:WMI status0 nhưng EAXffff,
driver trảEINVAL22;đã phục hồi stock,không thử30a3/PWM/profile. Xem
[bằng chứng thanh ghi](docs/SMM_ENABLE31_LOGGING_TRIAL_2026-10-28.md).
Xem [phạm vi và giới hạn](docs/LIMITED_FAN_EXPERIMENT_2026-10-28.md).
Đã thử riêng từng driver trên quạt 1: WMI raw100→150→100 đạt RPM lặp lại;
SMM PWM192 tác động RPM ngắn hạn nhưng vẫn báo BIOS-auto. Có log và CSV trong
[báo cáo so sánh](docs/FAN_DRIVER_COMPARISON_2026-10-28.md); chưa mở production.
Đã thử lại cùng trình tự A/B/A15–15–15giây,1Hz: SMM128/192/128 cho đuôi
5600/5600/5600RPM; WMI100/150/100 cho4100/5100/4100RPM. Xem
[phép thử chuẩn hóa](docs/STANDARDIZED_FAN_ABA_2026-10-28.md) và giới hạn kết luận.
Lần thử cùng100/150/100,quan sát đủ4 kênh:WMI đổi riêng quạt1 sau khởi tạo;
khởi tạo/phục hồi vẫn tác động các quạt khác. Có timeout PPD trước Custom.
Xem [số liệu cùng giá trị và ảnh hưởng kênh khác](docs/SAME_VALUES_CROSS_CHANNEL_2026-10-28.md).
Đã đạt4 kiểm tra helper trước `start` mà không ghi phần cứng; điều kiện mở
production và các điểm còn chặn nằm trong [readiness](docs/PRODUCTION_READINESS_2026-10-28.md).

Mã nguồn hiện là ứng viên **0.1.2+fanraw255.2**. **Điều khiển quạt production
trong ứng dụng vẫn bị khóa**: chưa có bản ghi xác nhận end-to-end cho đúng
payload đang chạy. Việc build hoặc cài file không tự mở khóa tính năng này.
Bản đã cài trên máy thử nghiệm có thể khác mã nguồn trong repo; hãy kiểm tra
payload trước khi thử một helper mới.

- Bốn kênh AWCC đã cho thấy thay đổi RPM với raw 64 ↔ 100 trong phép thử
  chẩn đoán riêng từng kênh. Fan 3 từng trễ khởi tạo và cần một lần thử lại.
- Payload ngày 24/10 đã đạt end-to-end raw 64 → 100 → 64 trên cả bốn
  quạt, cùng phục hồi khi stop, EOF, mất heartbeat và hết lease. Thử raw
  0 → 255 → 0 trên quạt 1 **không đạt tiêu chí ổn định** trong cửa sổ 15 giây;
  giữ 35 giây riêng từng đầu dải ở quạt 1–2 cho tail ổn định. Quạt 3 tại raw 0
  **bị guard RPM/boost dừng phép thử**, nên không thể mở toàn dải 0–255.
  Raw là ABI của firmware, không phải phần trăm RPM hay cam kết tốc độ tuyến tính.
- Thử lại quạt 3/raw 0 ngày 27/10 đã ACK nhưng helper tự kích hoạt guard
  RPM/boost và phục hồi sau khoảng 1,65 giây. Chuỗi dừng ngay, chưa thử 255.
  Snapshot Balanced/các giá trị 0 của observer nằm trong lúc phục hồi, không
  đủ kết luận quạt nào dừng vật lý. Xem [lần thử đầu dải mới](docs/FAN_ENDPOINTS_2026-10-27.md).
  Lần tiếp theo bỏ qua endpoint quạt 3 nhưng quạt 4/raw 0 cũng bị helper
  dừng và phục hồi; chuỗi dừng trước 255 và quạt 1–2. Không bỏ guard.
- Bản sửa Must fix ngày 26/10 đưa mọi giao dịch PPD của app vào profile helper
  dùng chung lock với fan, giữ helper phục hồi khi client timeout/đóng app,
  giới hạn thời gian reader và kiểm tra lại deadline ngay trước write.
  Desktop và helper đã cài khớp source; Balanced, Quiet và Performance đã
  được thử thật qua client đã cài, có read-back độc lập và trả về Performance.
  Fan helper hiện đã đạt thử raw 64 → 100 → 64 trên cả bốn kênh và phục hồi
  khi stop. Ngày 27/10 đã đạt thêm EOF, mất heartbeat và hết lease, có đối
  chiếu audit root cùng bốn mẫu phục hồi độc lập mỗi phiên.
  Gate vẫn đóng: chưa xác nhận toàn dải 0–255 và đường production UI.
  Xem [kiểm chứng phục hồi](docs/FAN_RECOVERY_2026-10-27.md).
  Xem [kết quả quạt mới](docs/FAN_VALIDATION_2026-10-26.md) và
  [biên bản cài đặt](docs/DEPLOYMENT_2026-10-26.md).
  Các chương trình ngoài dự án vẫn không tham gia lock này.

Thử tiếp Low Power trên payload mới bị timeout PPD và trùng thời điểm với
một soft lockup kernel 26 giây; máy đã phục hồi Performance. Balanced+ và
Custom tạm chưa thử tiếp. Xem [bằng chứng và phần còn chặn](docs/REMAINING_PROFILES_2026-10-26.md).

Đã cài bản sửa thời gian chờ mỗi lệnh PPD thành 60 giây và xác minh trạng
thái sau timeout trước khi quyết định phục hồi. Desktop/helper khớp source;
thử thật Performance → Low Power → Performance đạt, lần lượt 3,44/3,42 giây,
không có cảnh báo kernel mới trong khoảng thử. Lỗi khựng dài không tái hiện,
nên chưa xác minh nhánh timeout thật. Suite không ghi phần cứng
mới nhất đạt **463 tests, 0 lỗi, 0 skipped**. Đây không phải bản sửa lỗi treo
kernel hoặc bằng chứng mở khóa quạt; xem `PROJECT_STATUS.md`.

Xem [bản sửa Must fix](docs/MUST_FIX_REMEDIATION_2026-10-26.md),
[kết quả fan helper trước bản sửa](docs/PHASE5R_CURRENT_HELPER_VALIDATION.md),
[kiến trúc phiên quạt](docs/PHASE5N_BOUNDED_FAN_SESSION.md) và
[roadmap](docs/ROADMAP.md). Các báo cáo cũ ghi lại từng thời điểm thử nghiệm,
không mô tả trạng thái cài đặt hiện tại của một máy khác.

## Tính năng

- Tab LED có studio phối màu và hiệu ứng AlienFX cho toàn bộ hệ thống:
  - Bàn phím BABC: Điều khiển 84 phím độc lập (đã có bằng chứng ảnh thực tế; phím Space không có LED).
  - Thân máy (Chassis): 10 zone Stadium (ID 10–19 theo chiều kim đồng hồ), nút nguồn (ID 0), logo Alien (ID 1); không có Touchpad LED.
  - Hiệu ứng vi điều khiển API-v4 (Morph, Breathing, Spectrum, Rainbow Wave) chạy trực tiếp trên vi điều khiển thân máy (RAM tạm slot `0xFFFF`, 0% CPU).
  - Truyền phát thời gian thực (Live Streaming) cho bàn phím và thân máy qua helper có giới hạn độ dài dòng JSONL và kiểm tra vùng hợp lệ.
  - Hỗ trợ lưu/mở bản nháp phối màu cục bộ, đồng bộ màu theo thermal profile.
  Xem [phạm vi giao diện](docs/LED_UI_DESIGN.md) và [AI handoff LED](docs/AI_HANDOFF_LED_2026-10-30.md).

- Cuộn không bị kéo ngược khi telemetry cập nhật; biểu đồ dùng lại texture giữa các mẫu.
- Giao diện gaming với nền đen xanh, viền neon theo màu nhấn, menu nổi bật
  và số liệu monospace. Có bản sáng tương phản rõ, hỗ trợ cửa sổ hẹp/chữ lớn.

- Tự tìm alienware_wmi/dell_smm, đọc nhiệt độ CPU/GPU, RPM, boost, thermal
  profile và tài nguyên CPU/GPU/RAM trong luồng nền.
- Ưu tiên NVIDIA cho nhiệt độ GPU khi có dGPU; thiếu provider thì hiển thị
  trạng thái thiếu dữ liệu thay vì giá trị giả.
- Đồng hồ tròn ở Tài nguyên hiển thị CPU %, iGPU Intel %, GPU NVIDIA % và RAM %.
  Biểu đồ và các ô xung nhịp/dung lượng bên dưới giữ nguyên. Đồng hồ RPM, lịch sử và thống kê
  quạt chỉ xuất hiện ở trang Quạt. Tỷ lệ quạt dùng `fan_max` tham chiếu,
  không phải tốc độ tối đa đã hiệu chuẩn; dữ liệu thiếu/cũ hiện —. Vòng nét đứt
  phủ đủ 360° quanh số RPM xoay nhanh/chậm theo RPM, số đứng yên; dừng ở trang ẩn
  và tôn trọng tùy chọn animation.
- Tổng quan có bố cục Tài nguyên theo System Monitor: các biểu đồ CPU, RAM,
  GPU và nhiệt độ xếp dọc, có lưới thời gian, vùng tô nhẹ và chú giải.
  Các đường dùng nét liền. Nhiệt độ có 4 màu cố định: CPU xanh dương, GPU
  cam, RAM tím, cảm biến phụ xanh lá. CPU/GPU hiển thị tải và xung (% tối đa)
  bằng hai đường riêng. Lịch sử
  mặc định 1 phút, chọn được 2/5 phút, tối đa 1201 mẫu trong RAM; mẫu thiếu
  hoặc quá trễ tạo khoảng trống.
- Cài đặt có 5 màu nhấn, giao diện sáng/tối/theo hệ thống, bật/tắt hiệu ứng
  quạt và chọn thời lượng biểu đồ. Làm mới 250/500 ms hoặc 1/2/5 giây;
  tốc độ thực tế phụ thuộc cảm biến, không đọc chồng khi lần trước chưa xong.
- Thermal profile có allow-list, kiểm tra model/BIOS, nguồn AC và read-back.
  Low Power/Balanced/Performance đi qua PPD trong giao dịch của profile helper;
  Quiet/Balanced+/Custom dùng profile helper riêng. Custom là thermal profile,
  không đồng nghĩa quạt thủ công.
- Bốn thanh chọn AWCC raw chỉ gửi lệnh sau nút Áp dụng trong phiên Custom được
  xác thực và đã mở gate. Mặc định chúng không có quyền hardware write.
- Không có đường ghi PWM legacy hay lệnh SMM trong ứng dụng production.

## Chạy và kiểm thử

Cần Python 3.12+, GTK 4, libadwaita, PyGObject, Pycairo (`python3-cairo`)
và venv của Ubuntu. Biểu đồ không cần binding `python3-gi-cairo`. Giao diện
chạy dưới user thường; không dùng sudo để mở app.

~~~bash
./run.sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
~~~

Suite dùng sysfs giả và child process giả; nó không gửi lệnh điều khiển phần
cứng. Trên workspace có dữ liệu firmware cục bộ, bộ test no-write hiện tại đạt
**650 tests, 0 lỗi, 0 skipped** (chi tiết trong `PROJECT_STATUS.md`). Bản clone không có ACPI dump riêng của máy sẽ
skip một test đối chiếu bảng DSDT; các test giao diện còn tùy display/GTK sẵn
có. Xem [nguồn nghiên cứu và dữ liệu cục bộ](research/README.md).

## Cài đặt

Trên máy `merlin`, đã cài rule không hết hạn cho cả ba helper hiện có
(profile/phiên quạt/BOOST), chỉ trong phiên local và active. Không cấp root
chung hoặc mở gate Custom; xem [phạm vi và hoàn tác](docs/LOCAL_CONTROL_CENTER_POLICY.md).
Các ghi chú rule profile/fan tạm bên dưới là lịch sử đã được thay thế.

Chỉ cài ứng dụng desktop cho user hiện tại:

~~~bash
./tools/install-desktop.sh
~~~

Script build wheel offline và cài vào $XDG_DATA_HOME/alienware-control-center
(mặc định ~/.local/share/alienware-control-center nếu biến chưa được đặt).
Nó không cài privileged helper, PolicyKit, kernel module hay driver. Các script
tools/install-helper.sh và tools/install-fan-helper.sh thay file hệ thống,
được giữ tách riêng. Không chạy chúng như một bước cài app thông thường; cần
đánh giá payload, backup và kế hoạch kiểm chứng phần cứng riêng.

Kiểm tra helper đã cài bằng lệnh chỉ đọc:

~~~bash
python3 tools/check-helper.py
~~~

Kiểm kê controller LED chỉ từ sysfs, không mở HID hay gửi lệnh đèn:

~~~bash
python3 -B tools/check-led-devices.py
~~~

Trong báo cáo discovery lịch sử đã thấy controller thân máy `187c:0550` và bàn
phím `0d62:babc`; mapping khi đó chưa xác minh. Mapping hiện tại có bằng chứng
ảnh riêng ở phần Trạng thái. Xem [bằng chứng và bước tiếp](docs/LED_DISCOVERY_2026-10-28.md).

Nếu source mới không khớp helper hệ thống, các nút cần helper sẽ không khả dụng.
Production fan-control còn yêu cầu bản ghi xác nhận đúng hardware/payload; repo
không chứa và không tạo bản ghi đó.

## Cấu trúc và dữ liệu nghiên cứu

Trên máy cá nhân, rule tùy chọn cho `merlin` chuyển profile không nhập mật khẩu
đã được cài riêng. Rule chỉ áp dụng cho phiên được PolicyKit xác định local và
active; không mở quyền fan hoặc bỏ kiểm tra helper. Installer không tự cài rule
này. Xem [phạm vi và hoàn tác](docs/LOCAL_PROFILE_POLICY.md).

Ngày 27/10 có thêm rule fan helper tạm thời, riêng `merlin`/local/active,
hết hạn 11:30 ngày 28/10/2026; không mở sudo hoặc gate quạt production.
Xem [phạm vi, giới hạn và hoàn tác](docs/LOCAL_FAN_POLICY.md).

src/awcc_linux/ chứa GTK, telemetry, profile client/controller và fan
session/helper. tests/ dùng fake cho các đường ghi. data/ chứa desktop entry,
PolicyKit action và launcher. tools/ có installer/build script. docs/ giữ
kiến trúc, bằng chứng và các quyết định theo giai đoạn. research/ chứa runner
chẩn đoán, bản vá driver và phần source kernel nhỏ cần cho test offline.

.gitignore loại virtual environment, wheel, module biên dịch, archive kernel,
ACPI dump, transcript phần cứng, screenshot và snapshot/backup cũ trong
research/results/. Các file này vẫn ở máy đã tạo ra chúng; một số link đến
research/results/ trong báo cáo lịch sử vì thế không mở được từ bản clone.
Không dùng transcript thiếu để suy ra một chức năng đã được xác minh.

Ứng dụng khai báo GPL-3.0-or-later trong pyproject.toml; xem [LICENSE](LICENSE).
Mã kernel bên thứ ba trong research/ giữ nguyên SPDX và copyright của từng file.
