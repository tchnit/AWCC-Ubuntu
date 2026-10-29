# Nghiên cứu phần cứng

`led_packet_draft.py` là encoder thuần offline, không mở HID hoặc có CLI gửi
lệnh. Chỉ tạo một gói màu candidate thân máy;không phải giao dịch/phục hồi đã
kiểm chứng. Xem [đối chiếu giao thức LED](../docs/LED_PROTOCOL_REVIEW_2026-10-28.md).

Bản chẩn đoán31a3 trong `module-enable31-log` build offline bằng
`tools/build-smm-enable31-logging.sh`. Sau cấp phép riêng,harness được ghim
đúng bản mới và thử một31a3 enable:WMI status0/EAXffff→EINVAL,stock đã phục
hồi. Không thử30a3/PWM/profile hoặc bypass lỗi. Xem
[bằng chứng mới](../docs/SMM_ENABLE31_LOGGING_TRIAL_2026-10-28.md).

Các script trong thư mục này dành cho chẩn đoán có kiểm soát trên Alienware
x17 R1; một số script có thể gửi lệnh thật nếu được chạy với tham số xác nhận.
Không chạy chúng như một phần của cài đặt hoặc test suite thông thường.

`smm_manual_modes_probe.py` là phép thử mode từng quạt riêng:chỉenable1/2,
đọc nhanh qua4s,không ghi PWM thấp hoặc nạp driver. Bốn kênh đã thử nhưng
vẫn báoauto. Candidate global trongmodule-30a3 build bằng
`tools/build-experimental-30a3.sh`. Sau cấp phép riêng, công cụ
`smm_global_enable_probe.py` đã nạp tạm và thử duy nhất31a3 enable:EINVAL22,
đã trả driver gốc;không gửi30a3 hoặc ghi tốc độ. Không chứng minh phục hồi
global. Xem [kết quả mới](../docs/SMM_GLOBAL_ENABLE31_2026-10-28.md) và
[bối cảnh trước đó](../docs/SMM_MANUAL_METHODS_2026-10-28.md).

`dell_smm_pwm_sweep.py` chỉ chạy sau xác nhận riêng cho đủ4×226 điểm PWM0–225,
dùng probe `dell_smm_pwm_recheck.py` theo phiên nhỏ có guardian65s. Dừng ở lỗi
đầu tiên,không bỏ guard/ép tiếp/kill owner phục hồi. Lần thực tế mới đã dừng
ởpwm1=0;không phải quét hoàn tất. Xem [bằng chứng và giới hạn phục hồi](../docs/SMM_PWM_RANGE_2026-10-28.md).
Đường xác nhận riêng `--confirm-all-four-pwm-64-225` đã hoàn tất648 điểm
không gồm nhóm zero-state;không sửa checkpoint cũ hoặc mở production. Đây chỉ
là quan sát ngắn1s,không phải đủ904 điểm ban đầu hoặc hiệu chuẩn RPM. Xem
[run2](../docs/SMM_PWM_64_225_2026-10-28.md).

`fan_range_sweep.py` điều phối kiểm chứng 4×256 mức sau xác nhận riêng: mỗi
mức dùng runner/helper đã cài, hold 35 mẫu và xác minh phục hồi trước khi
chuyển tiếp. Mức không đạt không được tính thành công; lỗi an toàn/xác thực
làm tạm dừng, có checkpoint gắn payload để tiếp tục. Không bỏ guard hoặc
tạo chứng nhận. Xem [quy trình và tiến độ](../docs/FAN_RANGE_SWEEP_2026-10-27.md).

Repo giữ phần mã nguồn alienware_wmi đã tách từ Ubuntu HWE trong
sources/ubuntu-hwe-7.0/alienware/ để so sánh offline và chạy các source test.
Các archive kernel lớn, module .ko đã build và file Module.symvers được tạo
lại cục bộ và không đưa lên Git. Những bản sao kernel giữ SPDX/copyright gốc
và bản GPL-2.0 trong ../LICENSES/GPL-2.0.txt; chúng không phải mã gốc của
ứng dụng.

results/ là bằng chứng cục bộ: ACPI dump, JSONL, ảnh, bản backup source và
package theo từng lần thử. Thư mục này bị .gitignore loại vì có dữ liệu cụ
thể của máy/người dùng và không cần để chạy ứng dụng. Test đối chiếu DSDT sẽ
skip nếu thiếu bảng đã lưu; những test còn lại dùng fixture tổng hợp hoặc
source có trong repo. Báo cáo trong docs/ có thể nhắc đến các log này nhưng
không thay thế chúng bằng kết quả giả.
