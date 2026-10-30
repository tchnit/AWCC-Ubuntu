# Kiến trúc

LED frontend: `LedPage` → `LedDraftStore` lưu/mở JSON user scope; mở bản nháp
chỉ khôi phục preview và không tự load/apply khi mở app. Một nút riêng gửi đúng
một snapshot của vùng đang chọn qua `LedControlClient` → PolicyKit helper:
84 ID BABC đã xác minh,logo ID1,hoặc Stadium ID10–19. Root helper kiểm tra lại
schema,kích thước,thứ tự zone,machine/BIOS/kernel/USB/descriptor,lock và
competing handle. Space,nút nguồn và zone chưa xác minh không có đường ghi.
Preview động30FPS chỉ tạo CSS; mỗi lần bấm chỉ chụp một frame,không stream,
retry,autosave,startup apply,firmware save hay tự khôi phục. Source candidate
chưa được cài. Xem [thiết kế LED](LED_UI_DESIGN.md).

Max Speed one-shot (đã cài28/10):button trang Quạt → MaxSpeedClient →
PolicyKit helper riêng → cùng singleton → bốn ghi SMM255 cố định. Không vào
Custom,không đọc lại RPM/lặp/giữ tốc độ. Không nhận raw/channel tùy ý hoặc
thay production/session gate. Chưa hardware-validate endpoint mới;không bấm
nút trong lúc cài/kiểm thử phần mềm. Root helper/policy cũ giữ nguyên.
Xem [thiết kế và giới hạn](MAX_SPEED_ONCE_2026-10-28.md).

Follow-up cài đặt 28/10: bản sửa fan PPD dưới đây đã được sao lưu/cài, source
và helper khớp. Dùng đường validation-session có sẵn để thử quạt1 cùng
Stop/EOF/heartbeat/lease; không mở production hoặc rebase core pin. Bằng chứng
và giới hạn: [deployment mới](PPD_FIX_DEPLOYMENT_2026-10-28.md). Mô tả
"chưa cài" ngay dưới ghi lại giai đoạn workspace trước khi triển khai.

Follow-up 28/10 chỉ trong workspace: fan NativeFanPort hủy khởi tạo khi PPD
timeout hoặc exit khác0; không vào Custom sau lỗi dù readback có thể khớp.
Recovery vẫn đọc lại/phục hồi sau CLI lỗi, không hủy owner. Timeout20s, các
deadline và guard không đổi. Chưa cài: installed core vẫn bản cũ; source mới
không khớp hash lấy mẫu nên experimental gate từ chối. Không đổi pin bằng
chứng. Đây không phải sửa triệt để firmware stall hoặc late D-Bus commit.

Ngày 28/10, source bổ sung đường `experimental-session` tách khỏi production
`session`: checkbox mặc định tắt → client → helper kiểm tra opt-in root gắn
payload/hardware → cùng FanSession/NativeFanPort hiện có. Cả UI, client và
helper giới hạn106 điểm raw đã lấy mẫu đạt; core điều khiển/phục hồi phải
khớp hash bản lấy mẫu. Không thay guard, deadline hoặc recovery. Đã cài cùng
opt-in root riêng, chưa thử ghi phần cứng qua đường mới. Xem
[thiết kế thử nghiệm giới hạn](LIMITED_FAN_EXPERIMENT_2026-10-28.md) và
[biên bản cài đặt](DEPLOYMENT_LIMITED_2026-10-28.md).

Workspace candidate: [Phase 5N](PHASE5N_BOUNDED_FAN_SESSION.md) đã triển khai
FanClient → JSONL/PolicyKit fan helper riêng → FanSession → NativeFanPort, kèm
guardian root process độc lập. Bản sửa 26/10 đưa giao dịch PPD vào profile
helper dưới shared lock, giữ owner phục hồi khi client timeout/thoát app,
thêm reader process có thời hạn và kiểm tra deadline ngay trước write.
Bản sửa 26/10 đã cài và kiểm tra thật Balanced/Quiet/Performance qua client;
fan helper mới đã đạt raw 64/100/64 trên bốn kênh và stop recovery.
Ngày 27/10, EOF/heartbeat/lease recovery đã đạt trên cùng payload; toàn dải
và production UI vẫn còn thiếu, production gate vẫn đóng. Xem
[phục hồi mới](FAN_RECOVERY_2026-10-27.md) và
[kết quả mới](FAN_VALIDATION_2026-10-26.md).
Xem [chi tiết](MUST_FIX_REMEDIATION_2026-10-26.md). Các mô tả "future" bên
dưới là lịch sử thiết kế.

Follow-up đã cài ngày 26/10: mỗi lệnh PPD Set/phục hồi có timeout
60 giây. Timeout CLI vẫn phải qua bốn read-back PPD/platform trước khi quyết
định thành công hay phục hồi, dưới cùng lock. Client vẫn theo dõi helper nếu
quá 75 giây và không hủy owner phục hồi. Đây không phải deadline toàn giao
dịch hoặc bảo đảm kernel không treo; read-back không chứng minh một D-Bus
request đã kết thúc hoàn toàn. Timeout/lease của fan không thay đổi.
Performance → Low Power → Performance đã đạt trên payload follow-up; các
lần chuyển chỉ mất khoảng 3,4 giây, không kiểm chứng nhánh timeout thật.

## Nguyên tắc

Ứng dụng không đồng nhất “sysfs cho phép ghi” với “manual fan control ổn định”.
Mỗi tính năng đi qua capability gate dựa trên trạng thái đọc được và bằng chứng
thực nghiệm.

```text
GTK/libadwaita UI
       │ snapshots / intents
HardwareBackend (read-only, không cần root)
       │
Dynamic sysfs discovery
       ├── alienware_wmi (ưu tiên: nhiệt độ, RPM, fan boost)
       ├── dell_smm (legacy telemetry/fallback)
       └── platform-profile

Privileged profile helper (đã triển khai)
       ├── allow-list profile
       └── write + read-back verification

power-profiles-daemon qua profile helper (cùng transaction lock)
       ├── power-saver ↔ low-power
       ├── balanced ↔ balanced
       ├── performance ↔ performance
       └── read-back PPD + alienware_wmi/degradation/capability gate

Future AWCC boost helper (chưa mở khóa)
       ├── exact DMI/provider validation
       ├── thermal safety policy
       ├── write + RPM/read-back verification
       └── automatic rollback / watchdog
```

## Vì sao backend hiện chỉ đọc

- `pwmX_enable=1` từng được ghi nhưng đọc lại thành `2`.
- ghi `pwmX` làm RPM thay đổi, song chỉ là override tạm thời.
- firmware/EC tiếp tục điều khiển fan curve.
- `fan*_max` không phản ánh RPM vật lý tối đa trên máy này.

Candidate global SMM `0x34a3/0x35a3` sau đó cũng bị BIOS 1.27.0 từ chối bằng
`EINVAL`. Do đó UI không có slider PWM legacy. Đây là capability đã bị bác bỏ
cho command pair đó, không phải một control bị giấu.

Kernel hiện công bố một đường điều khiển khác qua `alienware_wmi`:
`fan1_boost` đến `fan4_boost`, giá trị 0–255. Đây là giao diện AWCC-native và
không yêu cầu global SMM takeover. Backend đã đọc và hiển thị các kênh này,
nhưng ghi boost vẫn khóa cho tới khi có thử nghiệm read-back/RPM/rollback riêng.

Backend coi AWCC là nguồn telemetry độc lập; không yêu cầu `dell_smm` phải tồn
tại. Nếu cả hai provider có cùng nhãn nhiệt độ, giá trị AWCC được ưu tiên và
các sensor có nhãn riêng của `dell_smm` vẫn được giữ làm fallback mở rộng.

## Fan curve engine (giai đoạn 5B)

`fan_curves.py` là planner thuần logic, không có quyền ghi sysfs. Nó cung cấp
Auto/Silent/Balanced/Performance/Gaming/Custom, nội suy tuyến tính, hysteresis
khi nhiệt độ giảm, minimum-change suppression, stale-sensor failsafe và ngưỡng
nhiệt khẩn cấp. Mọi quyết định mang cờ `may_write`; cờ này luôn false khi
`stable_manual_fan_control` chưa được backend xác minh.

`curve_runtime.py` định nghĩa một `FanActuator` interface hẹp và supervisor chỉ
được arm khi caller cung cấp capability manual đã xác minh. Supervisor phát
duty qua curve engine, theo dõi heartbeat và gọi `restore_automatic()` khi
timeout hoặc disarm. Hiện không có implementation sysfs/SMM production nào được
đăng ký, nên lớp này chỉ được unit-test bằng fake actuator.

Desktop UI không còn hiển thị hoặc lưu Fan modes, preview hay Custom curve: các
control này được gỡ để thiết kế lại. `fan_curves.py` và `curve_runtime.py` chỉ
còn là mã nghiên cứu/test, không phải actuator hay tính năng desktop hiện tại.
Privileged actuator tương lai phải có watchdog độc lập, heartbeat, rollback về
BIOS auto và kiểm tra read-back/RPM trước khi capability gate được mở.

Profile policy tách khỏi UI và helper. Profile từng không persistent trên cặp
model/BIOS này vẫn bị khóa bảo thủ trước write; nguyên nhân chỉ được kết luận
sau khi attribution được kiểm chứng. Riêng Quiet đã giữ 10 mẫu/2,9 giây khi PPD
active và `awccd` cô lập, nên được helper xác minh read-back 2,75 giây.
Performance cũng giữ cả PPD và platform profile ở bốn read-back trong hai giây
qua đúng đường PPD của app, nên được mở trên đường đó. Nếu PPD không hoạt động,
UI vẫn chặn fallback helper cho Performance vì đường đó chưa được kiểm chứng.
Phase 5K đã xác minh Low Power qua PPD và Balanced+/Custom qua profile ABI.
Trên x17 R1 / BIOS 1.27.0, cả sáu thermal profile đã mở trong bản 0.1.2;
Custom trên các model/BIOS khác vẫn khóa vì choices synthetic không đủ bằng
chứng. Custom được xác minh chỉ là thermal profile, không mở manual fan.
Write/read-back Custom đạt cả diagnostic và production-client end-to-end;
Custom → Low Power và Balanced+ → Balanced cũng đã được kiểm chứng, chi tiết ở
[Phase 5K](PHASE5K_ALL_THERMAL_PROFILES.md).
Helper yêu cầu AC, bốn fan BIOS auto và nhiệt độ <=50 °C trước khi vào Custom;
rollback Custom không còn đủ điều kiện sẽ về Balanced, báo rõ không phục hồi
được baseline cũ. Khi phát hiện socket `awccd`, backend còn chặn mọi write profile mới
vì một root controller bên ngoài đang cạnh tranh.

PPD và thermal profile là hai trạng thái khác nhau: Balanced+/Custom có thể
giữ mode CPU Balanced hoặc power-saver trước đó. Helper lưu đúng cặp baseline;
phục hồi CPU bằng mode PPD đã xác minh nếu cần, sau đó phục hồi thermal bằng
helper. Khi PPD bỏ qua một request cùng giá trị từ thermal profile khác, helper
dùng Balanced hoặc đi qua Balanced PPD rồi áp lại mode chuẩn trong cùng lock. Không
ghi Performance/Low Power trực tiếp qua helper để giải quyết alias.

## Lịch sử chỉ số ở Tổng quan

`telemetry_history.py` nhận snapshot từ poller hiện có; không đọc phần cứng
thêm. Bộ nhớ giữ tối đa 1201 mẫu, đủ 5 phút ở 250 ms/mẫu; mặc định hiển
thị 1 phút và chọn được 2/5 phút. Không ghi lịch sử ra đĩa.
Xung hiển thị theo % xung tối đa: CPU dùng trung bình `cpuinfo_max_freq`,
GPU dùng `clocks.max.graphics` trong cùng truy vấn NVIDIA hiện có. Thiếu
mốc tối đa sẽ hiện thiếu dữ liệu; tỷ lệ vượt 100% được giữ nguyên.
Giá trị thiếu, lỗi, stale và khoảng cách mẫu từ 10 giây tạo đoạn ngắt.
Trục thời gian dùng `CLOCK_BOOTTIME` để tính cả thời gian suspend; deadline
điều khiển vẫn dùng cơ chế monotonic hiện có.

`history_chart.py` vẽ bằng Pycairo rồi đưa ảnh lên GTK bằng `Gdk.MemoryTexture`,
không cần bridge `gi-cairo`. `ResourceMonitor` hiển thị đồng thời CPU, RAM,
GPU và nhiệt độ bằng các biểu đồ cùng dùng một `TelemetryHistory`.
Biểu đồ RPM nằm riêng ở trang Quạt và dùng chung lịch sử đó.
CPU/GPU ghép tải và % xung tối đa, với chú giải và mô tả accessibility riêng.
Biểu đồ không tạo mẫu hoặc gọi hardware setter.

`gauges.py` vẽ bốn đồng hồ tải CPU/iGPU/GPU/RAM (0–100 %) từ
ResourceMetrics đã cache và vòng nét đứt RPM phủ đủ 360° bằng Cairo/GTK texture.
RAM dùng (MemTotal - MemAvailable) / MemTotal. Tổng quan chỉ có đồng hồ tài nguyên; đồng hồ RPM, biểu đồ và thống kê quạt nằm riêng ở trang Quạt. `GaugePanel`
nhận cùng snapshot đã cache, giữ widget theo provider/kênh và không tạo
poller. Quạt chỉ có tỷ lệ khi `fan_max` tham chiếu hợp lệ; RPM và tỷ lệ
vượt mốc vẫn giữ nguyên, chỉ phần tô của vòng được chặn trong 0–100%.
Mốc tham chiếu không phải tốc độ tối đa đã hiệu chuẩn. Thiếu hoặc stale
hiện —, vòng không tô và có mô tả accessibility.
Vòng nét đứt quanh số RPM dùng tick của frame clock GTK khi RPM > 0 và
widget đang map;
unmap, RPM 0, dữ liệu thiếu/cũ hoặc tắt `gtk-enable-animations` sẽ gỡ tick.
Khi map lại sẽ khôi phục theo RPM đã cache. Góc tích lũy theo chênh lệch
thời gian frame và RPM, không nhảy pha khi đổi tốc độ. 3000 RPM tương ứng
một vòng hiển thị/giây để dễ nhìn; tốc độ hiển thị tỷ lệ với RPM. Chỉ vòng
ngoài quay, vòng trong và số giữ yên. Vòng quạt có 40 vạch phân bố đều đủ 360°, mỗi vạch chiếm 72% bước góc.
Các khe nhỏ đều nhau, không chừa góc trống lớn; sắc độ chuyển nhẹ giữ chuyển
động dễ thấy khi đạt 100% tham chiếu; không có icon cánh quạt riêng, timer
hoặc lần đọc mới.

## Preset và settings

Preset là lớp UI phía trên platform profile, không phải đường điều khiển fan
mới. `Auto` chỉ ghi nhớ lựa chọn “theo hệ thống” và không tạo hardware write;
`Balanced`/`Performance` gọi `power-profiles-daemon` khi khả dụng. `Yên tĩnh`
là hardware write đã xác minh: vì PPD không quản lý Quiet, nó gọi helper với
read-back 2,75 giây. Preset chỉ được lưu sau khi read-back thành công.
Performance degradation được hiển thị như cảnh báo API. Trên x17 R1 / BIOS
1.27.0, Performance chỉ được mở khi PPD công bố profile đó; fallback helper
vẫn bị chặn. Ứng dụng không tự áp preset khi khởi động.

Settings được lưu dạng JSON user scope với quyền `0600`: preset ưu tiên,
chu kỳ làm mới 250/500 ms hoặc 1/2/5 giây, màu nhấn trong allow-list,
sáng/tối/theo hệ thống, hiệu ứng vòng quạt và thời lượng biểu đồ 1/2/5 phút.
Lựa chọn được validate và chỉ áp dụng sau khi lưu thành công; lỗi lưu trả
control về giá trị trước đó. File cũ vẫn dùng được, field không biết bị bỏ.
Cập nhật preset dùng `dataclasses.replace` để giữ các tùy chỉnh giao diện.

Timer telemetry dùng `GLib.timeout_add` theo mili giây. `SnapshotPoller`
vẫn chỉ cho một lần đọc đang chạy, không xếp hàng khi bận. Đổi màu/chủ đề/
hiệu ứng/thời lượng chỉ render cache, không đọc mới. Màu đồng bộ cho vòng,
đường biểu đồ chính và accent GTK. Các đường biểu đồ/chú giải đều dùng
nét liền; khoảng trống do thiếu mẫu vẫn giữ nguyên. Biểu đồ nhiệt độ dùng
bốn màu cố định theo nhãn CPU/GPU/RAM/cảm biến phụ, độc lập với màu nhấn,
để đổi thứ tự hoặc nguồn cảm biến không làm lệch chú giải.
`Adw.StyleManager` quản lý theme, đổi dark mode cập nhật màu tương phản.
Bề mặt gaming định nghĩa màu nền/card/header/popover và chữ riêng cho sáng/
tối; CSS dùng lại accent, không thêm timer hay thư viện. Hero có biểu tượng
gamepad trang trí (role presentation), menu native giữ focus/checked, số
liệu monospace và các card có viền sắc nét. Hai đồng hồ nhiệt chia đều hàng;
vòng quạt nét đứt và biểu đồ nhiệt bốn màu/nét liền được giữ nguyên.
Hiệu ứng quạt cần cả tùy chọn ứng dụng và `gtk-enable-animations` cho phép.
Không có PWM, boost, SMM command hoặc secret trong settings.

## Privilege boundary dự kiến

Phần UI luôn chạy dưới user thường. Khi `power-profiles-daemon` active, mode mà
daemon công bố đi qua daemon để đồng bộ CPU driver và platform driver. Quiet
không thuộc mô hình PPD nhưng đã được kiểm chứng với PPD active, nên đi qua
helper nhỏ với allow-list và read-back nhiều lần. Những profile ngoài hai đường
này không mở mặc định. AWCC fan boost sẽ cần helper riêng hoặc API mở rộng với
allow-list theo kênh, thermal ceiling, stale-sensor detection, timeout và
rollback trước khi UI có control.

Nguồn iGPU Intel i915/xe dùng DRM fdinfo tại PCI *:00:02.0: chống đếm trùng
PCI/client/engine, chuẩn hóa delta thời gian theo capacity, lấy engine bận nhất,
giữ high-water mark khi bộ đếm lùi. Mẫu đầu/nguồn thiếu hiện —. Chỉ gồm tiến
trình có quyền đọc; không yêu cầu root. Worker tìm client mới mỗi 2 giây và đọc
client đã biết theo chu kỳ làm mới. Chỉ đồng hồ tròn dùng chỉ số iGPU mới;
biểu đồ và các ô thông tin bên dưới không thay đổi.
