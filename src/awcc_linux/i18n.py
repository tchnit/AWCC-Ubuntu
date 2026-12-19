from __future__ import annotations

import re
from typing import Any

TRANSLATIONS: dict[str, dict[str, str]] = {
    "vi": {
        # Navigation / Tabs
        "tab.overview": "Tổng quan",
        "tab.modes": "Chế độ",
        "tab.fans": "Quạt",
        "tab.led": "LED",
        "tab.settings": "Cài đặt",
        "nav.accessible_label": "Các phần của ứng dụng",

        # Header / Window
        "window.subtitle": "Hiệu năng · Nhiệt độ · Quạt",
        "header.refresh_tooltip": "Làm mới dữ liệu",
        "header.refresh_acc": "Làm mới dữ liệu phần cứng",
        "header.recovery_tooltip": "Dừng và khôi phục phiên quạt",

        # Status & Banners
        "status.sampling": "Đang lấy mẫu cảm biến…",
        "status.data_failure": "Không thể kết nối cảm biến phần cứng",
        "status.read_only": "Chế độ chỉ đọc",

        # Settings Page
        "settings.title": "Cài đặt",
        "settings.preferences_heading": "Tùy chỉnh",
        "settings.preferences_sub": "Tự lưu và áp dụng ngay cho người dùng hiện tại",
        "settings.preferences_desc": "",
        "settings.control_heading": "Thông tin điều khiển",
        "settings.control_sub": "Trạng thái hiện tại và nguồn điều khiển",

        # Settings Rows
        "settings.language_title": "Ngôn ngữ",
        "settings.language_sub": "Chọn ngôn ngữ hiển thị giao diện",
        "settings.automation_heading": "Tự động hóa, Cảnh báo & Khay hệ thống",
        "settings.automation_sub": "Tự chuyển mode theo sạc/pin, cảnh báo quá nhiệt/quạt dừng và thu gọn xuống khay hệ thống.",
        "settings.auto_power_title": "Tự động chuyển Profile và LED theo nguồn AC ↔ Pin",
        "settings.auto_power_sub": "Chỉ kích hoạt khi cắm hoặc rút sạc; không tự đổi lúc mở app.",
        "settings.ac_profile_title": "Profile khi cắm sạc (AC)",
        "settings.ac_profile_sub": "Chế độ sẽ áp dụng khi cắm bộ nguồn.",
        "settings.battery_profile_title": "Profile khi dùng Pin",
        "settings.battery_profile_sub": "Chế độ sẽ áp dụng khi rút sạc.",
        "settings.battery_stealth_title": "Tắt đèn LED khi rút sạc (Stealth)",
        "settings.battery_stealth_sub": "Tự tắt đèn LED khi chuyển sang pin để tiết kiệm điện.",
        "settings.anomaly_alerts_title": "Cảnh báo quá nhiệt và quạt bất thường",
        "settings.anomaly_alerts_sub": "Cảnh báo khi CPU/GPU giữ ≥ 90 °C hoặc quạt báo 0 RPM lúc máy nóng.",
        "settings.minimize_tray_title": "Thu nhỏ xuống khay hệ thống khi đóng",
        "settings.minimize_tray_sub": "Giữ biểu tượng ở thanh trên cùng để chuyển nhanh mode/Boost.",
        "tray.stale_summary": "Dữ liệu cũ · chờ mẫu mới",
        "tray.failed_summary": "Không cập nhật được telemetry",
        "settings.refresh_title": "Chu kỳ làm mới",
        "settings.refresh_sub": "Khoảng thời gian cập nhật dữ liệu",
        "settings.color_title": "Màu nhấn",
        "settings.color_sub": "Màu sắc chủ đạo của giao diện",
        "settings.theme_title": "Giao diện",
        "settings.theme_sub": "Chế độ màu sáng hoặc tối",
        "settings.history_title": "Thời lượng biểu đồ",
        "settings.history_sub": "Khoảng thời gian lưu biểu đồ",
        "settings.animation_title": "Hiệu ứng vòng quạt",
        "settings.animation_sub": "Vòng nét đứt xoay theo RPM",
        "settings.control_row_title_bios": "BIOS / EC đang kiểm soát",
        "settings.control_row_title_manual": "Ứng dụng đang kiểm soát quạt (Manual)",
        "settings.control_row_sub_bios": "BIOS / EC tự động điều chỉnh quạt.",
        "settings.control_row_sub_manual": "Phiên điều khiển quạt tùy biến đang hoạt động.",
        "settings.power_row_title": "Chế độ nguồn",

        # Themes
        "theme.system": "Theo hệ thống",
        "theme.light": "Sáng",
        "theme.dark": "Tối",

        # Accent colors
        "accent.violet": "Tím",
        "accent.blue": "Xanh dương",
        "accent.green": "Xanh lá",
        "accent.orange": "Cam",
        "accent.red": "Đỏ",

        # Units
        "unit.seconds": "{n} giây",
        "unit.minutes": "{n} phút",

        # Modes Page
        "modes.heading": "Chọn chế độ",
        "modes.sub": "Chọn chế độ hiệu năng phù hợp với nhu cầu",
        "modes.active_card": "Đang dùng",
        "modes.firmware_empty": "Firmware chưa công bố thermal profile nào.",
        "modes.profile_apply": "Áp dụng profile",
        "modes.select_mode": "Chọn chế độ",
        "modes.advanced_toggle": "Tất cả hồ sơ nhiệt · tùy chọn nâng cao",
        "modes.system": "Theo hệ thống",
        "modes.profile_desc_auto": "Giữ lựa chọn hiện tại của hệ thống.",
        "modes.profile_desc_low_power": "Tiết kiệm pin, giảm điện năng và giữ máy mát mẻ.",
        "modes.profile_desc_balanced": "Dùng hằng ngày, cân bằng hiệu năng và tiếng quạt.",
        "modes.profile_desc_quiet": "Ưu tiên máy chạy êm khi làm việc nhẹ.",
        "modes.profile_desc_performance": "Ưu tiên hiệu năng cho công việc nặng.",
        "modes.profile_low_power": "Tiết kiệm",
        "modes.profile_quiet": "Yên tĩnh",
        "modes.profile_balanced": "Cân bằng",
        "modes.profile_balanced_perf": "Cân bằng+",
        "modes.profile_performance": "Hiệu năng",
        "modes.profile_custom": "Custom (thermal)",

        # Overview Page
        "overview.resources_heading": "Tài nguyên",
        "overview.resources_sub": "CPU, bộ nhớ và GPU · cập nhật trực tiếp",
        "overview.card_running_fans": "Quạt đang chạy",
        "overview.card_cpu_usage": "Xung CPU / % CPU",
        "overview.card_gpu_usage": "Xung GPU / % GPU",
        "overview.card_ram": "RAM",

        # Fans Page
        "fans.heading": "Tốc độ quạt",
        "fans.sub": "Tốc độ đo thực tế · RPM được cập nhật liên tục",
        "fans.chart_title": "Lịch sử tốc độ quạt",
        "fans.empty": "Chưa tìm thấy kênh quạt để hiển thị.",
        "fans.advanced_toggle": "Hiện điều khiển quạt nâng cao",
        "fans.advanced_toggle_active": "Điều khiển quạt · phiên đang hoạt động",
        "fans.session_title": "Phiên Custom",
        "fans.experimental_toggle": "Thử nghiệm giới hạn · không phải production",
        "fans.start_button": "Bắt đầu phiên · tối đa 60 giây",
        "fans.stop_button": "Dừng và khôi phục",
        "fans.apply": "Áp dụng",
        "fans.max_speed_tooltip": "Bấm để gửi Boost một lần. Giữ Max Speed chưa được cấp quyền riêng.",
        "fans.max_speed_acc_label": "Max Speed — bấm để gửi Boost một lần",
        "fans.stale_data": "Dữ liệu cũ",
        "fans.missing_data": "Thiếu dữ liệu",

        # Notifications
        "notify.settings_saved": "Đã lưu tùy chỉnh giao diện.",
        "notify.settings_save_failed": "Không lưu được cài đặt: {exc}",
        "notify.led_sync_on": "Đã bật đồng bộ đèn theo Profile.",
        "notify.led_sync_off": "Đã tắt đồng bộ đèn theo Profile.",

        # LED Page
        "led.heading": "AlienFX Lighting",
        "led.sub": "Keyboard, alien logo and stadium ring",
        "led.title": "Điều khiển ánh sáng AlienFX",
        "led.badge": "ĐIỀU KHIỂN TRỰC TIẾP",
        "led.badge_tooltip": "Kết nối trực tiếp hệ thống đèn AlienFX trên laptop",
        "led.subtitle": "Chọn vùng trên mô hình, phối màu và áp dụng trực tiếp lên hệ thống đèn AlienFX.",
        "led.region_all": "Toàn bộ máy",
        "led.region_keyboard": "Bàn phím",
        "led.region_power": "Nút nguồn",
        "led.region_lid": "Logo Alien",
        "led.region_stadium": "Stadium",
        "led.keyboard_note": "X17 R1 · US / ANSI · 84 vùng LED BABC đã xác minh · Space không có LED",
        "led.stealth": "Tắt đèn (Dark)",
        "led.stealth_tooltip": "Tắt toàn bộ LED (màu đen #000000, độ sáng 0)",
        "led.select_all": "Chọn cả vùng",
        "led.editor_group": "Ánh sáng và hiệu ứng",
        "led.editor_group_desc": "Chọn mẫu có sẵn, hiệu ứng chuyển động hoặc phối màu tùy chỉnh cho vùng đã chọn.",
        "led.preset_combo": "Mẫu ánh sáng có sẵn",
        "led.preset_combo_sub": "Cấu hình nhanh màu và hiệu ứng được thiết lập sẵn",
        "led.custom_color": "Màu tùy chỉnh (HEX)",
        "led.custom_color_sub": "Nhập mã màu 6 ký tự hex áp dụng cho vùng đang chọn",
        "led.brightness": "Độ sáng đèn",
        "led.brightness_sub": "Điều chỉnh cường độ phát sáng AlienFX (0% – 100%)",
        "led.hardware_group": "Áp dụng ra phần cứng (AlienFX)",
        "led.hardware_group_desc": "Áp dụng màu sắc lên hệ thống đèn của laptop.",
        "led.auto_apply": "Tự động áp dụng ra đèn thật",
        "led.auto_apply_sub": "Tự động đồng bộ ngay khi chọn màu nhanh hoặc mẫu có sẵn",
        "led.restore_boot": "Khôi phục LED khi khởi động",
        "led.restore_boot_sub": "Tự động nạp lại màu sắc và hiệu ứng đã áp dụng mỗi khi đăng nhập",
        "led.apply_actions_title": "Ghi cấu hình ra đèn thật",
        "led.apply_actions_sub": "Gửi màu tĩnh cho vùng chọn hoặc toàn bộ máy",
        "led.apply_selection": "Gửi vùng chọn",
        "led.apply_all": "Áp dụng tất cả",
        "led.hw_effects_group": "Hiệu ứng phần cứng vi điều khiển (0% CPU)",
        "led.hw_effects_group_desc": "Chạy độc lập trên chip AlienFX x17 R1, tự duy trì kể cả khi đóng ứng dụng.",
        "led.hw_effect": "Hiệu ứng vi điều khiển",
        "led.hw_effect_sub": "Chế độ chạy độc lập trong chip phần cứng AlienFX",
        "led.hw_zone": "Vùng đèn phần cứng",
        "led.hw_zone_sub": "Vùng hỗ trợ hiệu ứng chuyển động độc lập của chip x17 R1",
        "led.hw_color_b": "Màu chuyển sắc B (Đảo sắc Morph)",
        "led.hw_color_b_sub": "Màu thứ hai khi chạy hiệu ứng chuyển sắc giữa 2 màu",
        "led.hw_tempo": "Tốc độ nhịp chip",
        "led.hw_tempo_sub": "Tần số chu kỳ xung của bộ tuần tự vi điều khiển",
        "led.hw_apply_title": "Nạp hiệu ứng vào chip",
        "led.hw_apply_sub": "Chạy hiệu ứng độc lập trực tiếp trên chip đèn",
        "led.flash_chip": "Nạp vào chip",
        "led.anim_group": "Hiệu ứng ánh sáng bàn phím (Animation)",
        "led.anim_group_desc": "Mô phỏng chuyển động thời gian thực 30 FPS trên ma trận 84 phím bàn phím.",
        "led.anim_effect": "Hiệu ứng chuyển động",
        "led.anim_speed": "Tốc độ hoạt ảnh",
        "led.anim_speed_sub": "Điều chỉnh nhịp chuyển động (0.5x – 3.0x)",
        "led.anim_direction": "Hướng chuyển động",
        "led.anim_direction_sub": "Hướng quét hoặc lan tỏa của hiệu ứng",
        "led.anim_sim_title": "Mô phỏng chuyển động trực quan",
        "led.anim_sim_sub": "Xem trước hoạt ảnh trên mô hình đồ họa (30 FPS)",
        "led.live_stream_title": "Truyền phát ra đèn thật (Live Streaming)",
        "led.live_stream_sub": "Liên tục truyền các frame hoạt ảnh thời gian thực (30 FPS) ra toàn bộ máy",
        "led.advanced_options": "Tùy chọn nâng cao và quản lý",
        "led.advanced_options_desc": "Đồng bộ hồ sơ nhiệt, quản lý tệp bản nháp và khôi phục cài đặt gốc.",
        "led.sync_profile_title": "Đồng bộ ánh sáng theo Profile",
        "led.sync_profile_sub": "Tự động chuyển màu sắc theo chế độ Yên tĩnh, Cân bằng hoặc Hiệu năng",
        "led.draft_mgmt_title": "Quản lý bản nháp ánh sáng (Drafts)",
        "led.draft_mgmt_sub": "Lưu trữ cấu hình tùy biến thành tệp để sử dụng lại",
        "led.draft_name": "Tên bản thiết kế",
        "led.draft_name_default": "Thiết kế của tôi",
        "led.draft_name_acc": "Tên bản nháp LED",
        "led.draft_actions": "Thao tác bản nháp",
        "led.draft_actions_sub": "Tải lại bản đã lưu hoặc ghi đè bản nháp hiện tại",
        "led.load_saved": "Mở bản đã lưu",
        "led.load_saved_tooltip": "Tải cấu hình ánh sáng đã lưu",
        "led.save_draft": "Lưu bản nháp",
        "led.save_draft_tooltip": "Lưu một bản nháp; thay thế bản đã lưu trước",
        "led.storage_status": "Trạng thái lưu trữ",
        "led.storage_status_initial": "Hồ sơ cấu hình ánh sáng lưu cục bộ",
        "led.ram_hex_title": "Mã hex gói tin RAM (0xFFFF / BABC)",
        "led.ram_hex_sub": "Các byte HID thực tế được nạp vào RAM của vi điều khiển đèn",
        "led.ram_hex_copy": "Sao chép",
        "led.factory_reset": "Khôi phục mặc định",
        "led.factory_reset_sub": "Đặt lại màu sắc và hiệu ứng về trạng thái ban đầu của hệ thống",
        "led.reset_button": "Đặt lại",
        "led.reset_button_tooltip": "Đặt lại màu sắc và hiệu ứng về mặc định",
    },
    "en": {
        # Navigation / Tabs
        "tab.overview": "Overview",
        "tab.modes": "Modes",
        "tab.fans": "Fans",
        "tab.led": "LED",
        "tab.settings": "Settings",
        "nav.accessible_label": "Application sections",

        # Header / Window
        "window.subtitle": "Performance · Thermals · Fans",
        "header.refresh_tooltip": "Refresh hardware telemetry",
        "header.refresh_acc": "Refresh hardware telemetry",
        "header.recovery_tooltip": "Stop and recover fan session",

        # Status & Banners
        "status.sampling": "Sampling sensors…",
        "status.data_failure": "Cannot connect to hardware sensors",
        "status.read_only": "Read-only mode",

        # Settings Page
        "settings.title": "Settings",
        "settings.preferences_heading": "Preferences",
        "settings.preferences_sub": "Automatically saved and applied immediately for current user",
        "settings.preferences_desc": "",
        "settings.control_heading": "Control Status",
        "settings.control_sub": "Current hardware state and active control source",

        # Settings Rows
        "settings.language_title": "Language",
        "settings.language_sub": "Select display language",
        "settings.automation_heading": "Automation, Alerts & System Tray",
        "settings.automation_sub": "Auto-switch profiles on AC/Battery, alert on overheat/fan stall, and minimize to tray.",
        "settings.auto_power_title": "Auto-switch Profile and LED on AC ↔ Battery",
        "settings.auto_power_sub": "Triggers only on plug/unplug events; never changes profile on startup.",
        "settings.ac_profile_title": "Profile on AC Power",
        "settings.ac_profile_sub": "Applied when AC adapter is connected.",
        "settings.battery_profile_title": "Profile on Battery",
        "settings.battery_profile_sub": "Applied when running on battery.",
        "settings.battery_stealth_title": "Stealth Dark LED on Battery",
        "settings.battery_stealth_sub": "Turn off LEDs when unplugged to save battery.",
        "settings.anomaly_alerts_title": "Overheat and Fan Stall Alerts",
        "settings.anomaly_alerts_sub": "Alert when CPU/GPU stays ≥ 90 °C or a fan reports 0 RPM while hot.",
        "settings.minimize_tray_title": "Minimize to System Tray on Close",
        "settings.minimize_tray_sub": "Keep tray icon active for quick profile/Boost switching.",
        "tray.stale_summary": "Stale data · awaiting fresh sample",
        "tray.failed_summary": "Unable to update telemetry",
        "settings.refresh_title": "Refresh Interval",
        "settings.refresh_sub": "Telemetry update interval",
        "settings.color_title": "Accent Color",
        "settings.color_sub": "Primary interface accent color",
        "settings.theme_title": "Theme",
        "settings.theme_sub": "Light or dark color appearance",
        "settings.history_title": "Chart Duration",
        "settings.history_sub": "Time window displayed on history charts",
        "settings.animation_title": "Fan Ring Animation",
        "settings.animation_sub": "Dashed ring rotates according to RPM",
        "settings.control_row_title_bios": "BIOS / EC in control",
        "settings.control_row_title_manual": "Manual fan control active",
        "settings.control_row_sub_bios": "BIOS / EC manages fan curves automatically.",
        "settings.control_row_sub_manual": "Custom fan control session is currently running.",
        "settings.power_row_title": "Power Profile",

        # Themes
        "theme.system": "Follow System",
        "theme.light": "Light",
        "theme.dark": "Dark",

        # Accent colors
        "accent.violet": "Purple",
        "accent.blue": "Blue",
        "accent.green": "Green",
        "accent.orange": "Orange",
        "accent.red": "Red",

        # Units
        "unit.seconds": "{n} seconds",
        "unit.minutes": "{n} minutes",

        # Modes Page
        "modes.heading": "Select Mode",
        "modes.sub": "Choose a performance mode for your workload",
        "modes.active_card": "Active Profile",
        "modes.firmware_empty": "Firmware has not advertised any thermal profiles.",
        "modes.profile_apply": "Apply Profile",
        "modes.select_mode": "Select Mode",
        "modes.advanced_toggle": "All thermal profiles · advanced options",
        "modes.system": "Follow System",
        "modes.profile_desc_auto": "Keep current system selection.",
        "modes.profile_desc_low_power": "Save battery, lower power draw, and keep thermals cool.",
        "modes.profile_desc_balanced": "Everyday use, balanced performance and fan acoustics.",
        "modes.profile_desc_quiet": "Prioritize quiet operation for light workloads.",
        "modes.profile_desc_performance": "Prioritize performance for heavy workloads.",
        "modes.profile_low_power": "Battery Saver",
        "modes.profile_quiet": "Quiet",
        "modes.profile_balanced": "Balanced",
        "modes.profile_balanced_perf": "Balanced+",
        "modes.profile_performance": "Performance",
        "modes.profile_custom": "Custom (thermal)",

        # Overview Page
        "overview.resources_heading": "Resources",
        "overview.resources_sub": "CPU, memory and GPU · live updates",
        "overview.card_running_fans": "Active Fans",
        "overview.card_cpu_usage": "CPU Clock / % CPU",
        "overview.card_gpu_usage": "GPU Clock / % GPU",
        "overview.card_ram": "RAM",

        # Fans Page
        "fans.heading": "Fan Speed",
        "fans.sub": "Actual measured speed · RPM continuously updated",
        "fans.chart_title": "Fan Speed History",
        "fans.empty": "No fan channels found to display.",
        "fans.advanced_toggle": "Show advanced fan controls",
        "fans.advanced_toggle_active": "Fan control · session active",
        "fans.session_title": "Custom Session",
        "fans.experimental_toggle": "Limited trial · not for production",
        "fans.start_button": "Start session · max 60 seconds",
        "fans.stop_button": "Stop and restore",
        "fans.apply": "Apply",
        "fans.max_speed_tooltip": "Tap to request Boost once. Max Speed hold requires separate authorization.",
        "fans.max_speed_acc_label": "Max Speed — tap to request Boost once",
        "fans.stale_data": "Stale data",
        "fans.missing_data": "Missing data",

        # Notifications
        "notify.settings_saved": "Preferences saved.",
        "notify.settings_save_failed": "Could not save settings: {exc}",
        "notify.led_sync_on": "Profile lighting sync enabled.",
        "notify.led_sync_off": "Profile lighting sync disabled.",

        # LED Page
        "led.heading": "AlienFX Lighting",
        "led.sub": "Keyboard, alien logo and stadium ring",
        "led.title": "AlienFX Lighting Control",
        "led.badge": "DIRECT CONTROL",
        "led.badge_tooltip": "Direct hardware control of AlienFX lighting",
        "led.subtitle": "Select zones on model, customize colors, and apply directly to AlienFX hardware.",
        "led.region_all": "Entire System",
        "led.region_keyboard": "Keyboard",
        "led.region_power": "Power Button",
        "led.region_lid": "Alien Logo",
        "led.region_stadium": "Stadium Ring",
        "led.keyboard_note": "X17 R1 · US / ANSI · 84 verified BABC LED zones · Space has no LED",
        "led.stealth": "Dark Mode (Off)",
        "led.stealth_tooltip": "Turn off all LEDs (black #000000, brightness 0)",
        "led.select_all": "Select All",
        "led.editor_group": "Lighting and Effects",
        "led.editor_group_desc": "Choose a preset, dynamic effect, or customize colors for the selected zone.",
        "led.preset_combo": "Lighting Presets",
        "led.preset_combo_sub": "Quick colors and predefined lighting patterns",
        "led.custom_color": "Custom Color (HEX)",
        "led.custom_color_sub": "Enter 6-digit hex color code for the selected zone",
        "led.brightness": "Brightness",
        "led.brightness_sub": "Adjust AlienFX brightness level (0% – 100%)",
        "led.hardware_group": "Apply to Hardware (AlienFX)",
        "led.hardware_group_desc": "Apply lighting colors to your laptop hardware.",
        "led.auto_apply": "Auto Apply to Hardware",
        "led.auto_apply_sub": "Automatically sync to hardware when picking quick colors or presets",
        "led.restore_boot": "Restore LEDs on Startup",
        "led.restore_boot_sub": "Automatically replay last applied colors and chip effects at login",
        "led.apply_actions_title": "Apply to Hardware",
        "led.apply_actions_sub": "Apply static colors to selection or entire laptop",
        "led.apply_selection": "Apply Selection",
        "led.apply_all": "Apply All",
        "led.hw_effects_group": "Hardware Effects (0% CPU)",
        "led.hw_effects_group_desc": "Runs autonomously on AlienFX chip, persists even after closing app.",
        "led.hw_effect": "Hardware Effect",
        "led.hw_effect_sub": "Autonomous effect running inside AlienFX microcontroller",
        "led.hw_zone": "Target Zone",
        "led.hw_zone_sub": "Zones supporting independent hardware animations",
        "led.hw_color_b": "Secondary Morph Color B",
        "led.hw_color_b_sub": "Second color for two-color gradient morph effect",
        "led.hw_tempo": "Microcontroller Tempo",
        "led.hw_tempo_sub": "Pulse cycle frequency of the hardware sequencer",
        "led.hw_apply_title": "Flash to Chip",
        "led.hw_apply_sub": "Run autonomous effect directly on the LED chip",
        "led.flash_chip": "Flash to Chip",
        "led.anim_group": "Software Animation Simulation",
        "led.anim_group_desc": "Simulate dynamic lighting animations (30 FPS) on keyboard matrix.",
        "led.anim_effect": "Animation Effect",
        "led.anim_speed": "Effect Speed",
        "led.anim_speed_sub": "Adjust animation tempo (0.5x – 3.0x)",
        "led.anim_direction": "Direction",
        "led.anim_direction_sub": "Light wave propagation direction",
        "led.anim_sim_title": "Visual Animation Simulation",
        "led.anim_sim_sub": "Preview animations on graphics model (30 FPS)",
        "led.live_stream_title": "Live Stream to Hardware",
        "led.live_stream_sub": "Continuously stream real-time animation frames (30 FPS) to hardware",
        "led.advanced_options": "Advanced Options and Management",
        "led.advanced_options_desc": "Sync thermal profiles, manage design drafts, and reset defaults.",
        "led.sync_profile_title": "Sync Lighting with Profile",
        "led.sync_profile_sub": "Automatically switch lighting colors with Quiet, Balanced, or Performance",
        "led.draft_mgmt_title": "Draft Management (Drafts)",
        "led.draft_mgmt_sub": "Save custom presets to file for later use",
        "led.draft_name": "Design Name",
        "led.draft_name_default": "My Custom Draft",
        "led.draft_name_acc": "LED draft name",
        "led.draft_actions": "Draft Actions",
        "led.draft_actions_sub": "Reload saved preset or overwrite current draft",
        "led.load_saved": "Load Saved",
        "led.load_saved_tooltip": "Load saved lighting configuration",
        "led.save_draft": "Save Draft",
        "led.save_draft_tooltip": "Save draft; replaces previous saved draft",
        "led.storage_status": "Storage Status",
        "led.storage_status_initial": "Local lighting profile storage",
        "led.ram_hex_title": "RAM Hex Packets (0xFFFF / BABC)",
        "led.ram_hex_sub": "Actual HID bytes written into volatile controller RAM",
        "led.ram_hex_copy": "Copy",
        "led.factory_reset": "Factory Reset",
        "led.factory_reset_sub": "Reset colors and effects to default system state",
        "led.reset_button": "Reset",
        "led.reset_button_tooltip": "Reset colors and effects to default",
    },
}

MESSAGE_MAP_EN: dict[str, str] = {
    # Backend capabilities reasons
    "Phát hiện socket awccd: controller root bên ngoài có thể ghi profile và fan boost.":
        "awccd socket detected: external root controller may write profile and fan boost.",
    "AWCC có telemetry quạt nhưng không công bố trạng thái takeover kiểu dell_smm.":
        "AWCC provides fan telemetry but does not report dell_smm-style takeover.",
    "Không tìm thấy telemetry quạt từ AWCC hoặc dell_smm.":
        "No fan telemetry found from AWCC or dell_smm.",
    "Driver không công bố trạng thái pwm_enable.":
        "Driver does not report pwm_enable state.",
    "Tất cả kênh pwm_enable đang ở 2 (BIOS/automatic).":
        "All pwm_enable channels are at 2 (BIOS/automatic).",
    "Driver báo manual, nhưng cần kiểm chứng khả năng duy trì trước khi điều khiển.":
        "Driver reports manual, but stability must be verified before control.",
    "Các kênh quạt đang có trạng thái điều khiển không đồng nhất.":
        "Fan channels report non-uniform control states.",
    "Driver đang công bố per-fan auto state; không thấy global SMM takeover.":
        "Driver reports per-fan auto state; no global SMM takeover observed.",
    "Stable manual takeover chưa được backend xác minh.":
        "Stable manual takeover has not been verified by backend.",
    "alienware_wmi công bố AWCC fan boost 0–255; write/read-back đã hoạt động nhưng chưa có bằng chứng RPM/takeover ổn định. Custom thermal profile không cung cấp fan curve hoặc manual RPM.":
        "alienware_wmi reports AWCC fan boost 0–255; write/read-back verified, but no evidence of stable RPM/takeover. Custom thermal profile does not provide fan curves or manual RPM.",
    "GPU: không có dữ liệu nhiệt độ hợp lệ.":
        "GPU: no valid temperature data.",
    "Phát hiện awccd đang chạy: profile/fan boost có thể bị controller bên ngoài ghi đè.":
        "awccd running: profile/fan boost may be overwritten by external controller.",

    # Profile policy and status reasons
    "Custom chưa được kiểm chứng trên model/BIOS này; driver quảng bá profile đó không đồng nghĩa với hỗ trợ firmware.":
        "Custom is unverified on this model/BIOS; driver advertising the profile does not imply firmware support.",
    "Performance chỉ được xác minh qua power-profiles-daemon; fallback privileged helper vẫn khóa.":
        "Performance verified only via power-profiles-daemon; privileged helper fallback remains locked.",
    "Low Power chỉ được xác minh qua power-profiles-daemon; fallback privileged helper vẫn khóa.":
        "Low Power verified only via power-profiles-daemon; privileged helper fallback remains locked.",
    "Dữ liệu phần cứng đã cũ; làm mới thành công trước khi đổi profile.":
        "Hardware data is stale; refresh telemetry before changing profile.",
    "awccd đang chạy và ép profile/fan boost từ cấu hình riêng; dừng controller này trước khi ứng dụng gửi profile.":
        "awccd is running and enforcing profile/fan boost; stop this controller before sending profile.",
    "Profile chưa được policy cho phép.":
        "Profile not allowed by policy.",
    "Chỉ lưu lựa chọn; không gửi lệnh phần cứng.":
        "Saves selection only; no hardware command sent.",
    "Profile này không thuộc power-profiles-daemon; dùng privileged helper với read-back 2,75 giây.":
        "Profile is not managed by power-profiles-daemon; uses privileged helper with 2.75s read-back.",
    "Privileged helper chưa khả dụng hoặc cần cập nhật.":
        "Privileged helper unavailable or requires update.",
    "Thermal profile firmware, không phải fan curve/manual RPM. Cần AC, BIOS auto và CPU/GPU ≤ 50 °C; chọn Tiết kiệm để hạ nhiệt trước.":
        "Firmware thermal profile, not fan curve/manual RPM. Requires AC, BIOS auto, and CPU/GPU ≤ 50 °C; select Low Power to cool down first.",
    "Đổi qua power-profiles-daemon và xác minh cả PPD lẫn Alienware platform profile; BIOS / EC vẫn kiểm soát quạt.":
        "Changed via power-profiles-daemon, verifying PPD and Alienware platform profile; BIOS / EC controls fans.",
    "Mode không thuộc power-profiles-daemon.":
        "Mode is not managed by power-profiles-daemon.",

    # Client and helper notifications
    "Thử nghiệm giới hạn; không phải production.":
        "Limited trial; not for production.",
    "Production vẫn cần kiểm chứng riêng.":
        "Production still requires independent verification.",
    "Đang xác thực và khởi tạo phiên Custom có watchdog…":
        "Authenticating and initializing watchdog-backed Custom session…",
    "Mức raw chưa đạt lấy mẫu hoặc đã lỗi; không gửi lệnh.":
        "Raw level outside sampled points or invalid; command not sent.",
    "Chờ ít nhất 2 giây giữa các lần đổi boost.":
        "Wait at least 2 seconds between boost adjustments.",
    "Đưa kênh đang khác raw 100 về 100 trước khi đổi quạt khác.":
        "Reset non-100 channel to 100 before switching fans.",
    "Đang dừng và khôi phục; chưa được coi là hoàn tất.":
        "Stopping and recovering; not yet completed.",
    "Phiên Custom có thời hạn; raw không phải % RPM.":
        "Time-limited Custom session; raw is not % RPM.",
    "Sai ACK; yêu cầu khôi phục.":
        "Invalid ACK; recovery requested.",
    "Boost đã được ghi và đọc lại; RPM có quán tính.":
        "Boost written and read back; RPM has inertia.",
    "Hết thời gian phiên; đang chờ xác minh khôi phục.":
        "Session timed out; awaiting recovery verification.",
    "Fan helper từ chối.":
        "Fan helper rejected.",
    "Không ghi phần cứng.":
        "No hardware written.",
    "Chưa mở phiên điều khiển boost.":
        "No boost control session active.",
    "Đã gửi yêu cầu mức cao nhất một lần tới 4 quạt. Không hậu kiểm RPM; BIOS có thể tự điều chỉnh lại.":
        "Sent maximum speed request once to 4 fans. RPM not verified; BIOS may readjust.",
    "Helper đang chờ hoặc chưa kết thúc; không gửi thêm và không hủy tiến trình ghi.":
        "Helper busy or pending; no commands sent.",
    "Profile không được ứng dụng cho phép.":
        "Profile not allowed by application.",
    "Profile đã được đổi và giữ ổn định.":
        "Profile changed and held stable.",
    "Không đổi được profile.":
        "Could not change profile.",
    "Yêu cầu xác thực đã bị hủy.":
        "Authentication was cancelled.",
    "Đang yêu cầu mức quạt cao nhất một lần…":
        "Requesting maximum fan speed once…",
    "Dữ liệu phần cứng đã cũ; làm mới thành công trước khi bắt đầu phiên quạt.":
        "Hardware data is stale; refresh telemetry before starting fan session.",
    "Chọn Balanced/Performance và chờ thao tác profile hoàn tất trước.":
        "Select Balanced/Performance and wait for profile operation to complete.",
    "Chọn Custom và chờ thao tác profile hoàn tất trước.":
        "Select Custom and wait for profile operation to complete.",
    "Chưa thể xác nhận phiên quạt khi cửa sổ chưa sẵn sàng.":
        "Cannot confirm fan session while window is not ready.",
    "Điều kiện phiên quạt đã thay đổi; không bắt đầu.":
        "Fan session conditions changed; aborted.",
    "Chưa thể bắt đầu phiên quạt.":
        "Could not start fan session.",
    "Cần Custom và dữ liệu phần cứng mới trước khi gửi mức quạt.":
        "Requires Custom mode and fresh hardware telemetry before sending fan speed.",
    "Chưa có phiên quạt đã xác nhận.":
        "No confirmed fan session active.",
    "Chưa có snapshot hệ thống.":
        "No system snapshot available.",
    "Chờ yêu cầu quạt kết thúc hoặc dừng và khôi phục phiên trước khi đổi profile.":
        "Wait for fan request to complete or stop and recover session before changing profile.",
    "Chưa có snapshot hệ thống để áp dụng preset.":
        "No system snapshot available to apply preset.",
    "Chế độ này đang được chọn; giữ nguyên trạng thái hệ thống.":
        "This mode is already selected; preserving current system state.",
    "Đã bật đồng bộ đèn theo Profile.":
        "Profile lighting sync enabled.",
    "Đã tắt đồng bộ đèn theo Profile.":
        "Profile lighting sync disabled.",
    "Đã lưu tùy chỉnh giao diện.":
        "Preferences saved.",
    "Chưa tìm thấy kênh quạt để hiển thị.":
        "No fan channels found to display.",
    "Hiện điều khiển quạt nâng cao":
        "Show advanced fan controls",
    "Điều khiển quạt · phiên đang hoạt động":
        "Fan control · session active",
    "Phiên Custom":
        "Custom Session",
    "Thử nghiệm giới hạn · không phải production":
        "Limited trial · not for production",
    "Thử nghiệm quạt giới hạn, không phải production":
        "Limited fan trial, not for production",
    "Bắt đầu phiên · tối đa 60 giây":
        "Start session · max 60 seconds",
    "Dừng và khôi phục":
        "Stop and restore",
    "Tất cả hồ sơ nhiệt · tùy chọn nâng cao":
        "All thermal profiles · advanced options",
    "Mức yêu cầu · raw 100 · chưa gửi":
        "Requested · raw 100 · pending send",
    "Chỉ dùng trong phiên Custom đã được helper xác nhận.":
        "Only usable in Custom session verified by helper.",
    "Đang kiểm tra helper…":
        "Checking helper…",
    "LED helper đang xử lý; vui lòng chờ…":
        "LED helper is processing; please wait…",
    "Sẵn sàng áp dụng thiết kế lên đèn thật.":
        "Ready to apply design to hardware.",
    "Sẵn sàng nạp hiệu ứng phần cứng vào vi điều khiển.":
        "Ready to flash hardware effect into microcontroller.",
    "Đang áp dụng toàn bộ đèn trên máy…":
        "Applying to all system LEDs…",
    "Đang chờ xác thực và gửi một frame…":
        "Waiting for verification and sending frame…",
    "Hồ sơ cấu hình ánh sáng lưu cục bộ":
        "Local lighting profile storage",
    "Thiết kế của tôi":
        "My Custom Draft",
    "Tên bản nháp LED":
        "LED draft name",
    "Tải cấu hình ánh sáng đã lưu":
        "Load saved lighting configuration",
    "Lưu một bản nháp; thay thế bản đã lưu trước":
        "Save draft; replaces previous saved draft",
    "Đặt lại màu sắc và hiệu ứng về mặc định":
        "Reset colors and effects to default",
    "Yên tĩnh / Dịu nhẹ":
        "Quiet / Soft Blue",
    "Cân bằng / Alienware Violet":
        "Balanced / Alienware Violet",
    "Hiệu năng / Đỏ Chiến trận":
        "Performance / Battle Red",
    "Tiết kiệm điện / Stealth Dark":
        "Low Power / Stealth Dark",
    "Có thay đổi chưa lưu vào hồ sơ":
        "Unsaved changes in profile",
    "Hãy sửa màu HEX không hợp lệ trước khi lưu.":
        "Fix invalid HEX color before saving.",
    "Đã lưu cấu hình ánh sáng vào máy":
        "Saved lighting configuration to disk",
    "Đã mở cấu hình ánh sáng đã lưu":
        "Loaded saved lighting configuration",
    "Đã khôi phục cài đặt gốc của hệ thống":
        "Restored system factory defaults",
    "Đang bật đồng bộ · Sẽ tự chuyển màu khi đổi Profile":
        "Sync enabled · Colors will change when profile changes",
    "Chế độ đồng bộ: Tắt · Giữ nguyên thiết kế tùy chỉnh":
        "Sync mode: Off · Preserving custom colors",
    "Không thể mở phiên truyền phát đèn.":
        "Could not open hardware streaming session.",
    "Mô phỏng dừng · Đang hiển thị màu tĩnh":
        "Simulation stopped · Displaying static colors",
    "Chassis LED helper không khả dụng.":
        "Chassis LED helper is unavailable.",
    "Ghi đồng thời toàn bộ Bàn phím, Nút nguồn, Logo và Stadium.":
        "Simultaneously write Keyboard, Power Button, Logo, and Stadium.",
    "Ghi frame chuyển động hiện tại ra toàn bộ đèn của laptop.":
        "Write current animated frame to all laptop lighting.",
    "Chọn một vùng cụ thể trên mô hình.":
        "Select a specific zone on the model.",
    "Bắt đầu THỬ NGHIỆM giới hạn?":
        "Start limited TRIAL?",
    "Bắt đầu phiên điều khiển quạt?":
        "Start fan control session?",
    "Hủy":
        "Cancel",
    "Bắt đầu phiên":
        "Start Session",
    "Bàn phím chỉ hỗ trợ một frame tĩnh hoặc mô phỏng phần mềm.":
        "Keyboard only supports static frames or software animation.",
    "Không thể gửi frame bàn phím; đã dừng truyền phát.":
        "Could not send keyboard frame; streaming stopped.",
    "Không thể gửi frame khung máy; đã dừng truyền phát.":
        "Could not send chassis frame; streaming stopped.",
    "Đã khóa giữ Max Speed 5 phút (lặp mỗi 3s). Bấm 1 lần để tắt hoặc giữ thêm 5s để khóa vĩnh viễn.":
        "Locked Max Speed hold loop for 5 minutes (every 3s). Tap once to stop or hold 5s more for permanent lock.",
    "Đã khóa giữ Max Speed vĩnh viễn (lặp mỗi 3s). Bấm 1 lần để tắt khóa.":
        "Max Speed locked permanently (every 3s). Tap once to unlock.",
}


def t(key: str, lang: str = "vi", **kwargs: Any) -> str:
    bundle = TRANSLATIONS.get(lang) or TRANSLATIONS["vi"]
    template = bundle.get(key) or TRANSLATIONS["vi"].get(key, key)
    if kwargs:
        return template.format(**kwargs)
    return template


def t_message(msg: str | None, lang: str = "vi") -> str:
    if not msg:
        return ""
    if lang != "en":
        return msg

    if msg in MESSAGE_MAP_EN:
        return MESSAGE_MAP_EN[msg]

    # Regex and pattern based translations
    match = re.fullmatch(r"Kernel (.+) chưa được kiểm chứng cho Max Speed; cần (.+)\.", msg)
    if match:
        return f"Kernel {match.group(1)} is not verified for Max Speed; requires {match.group(2)}."
    match = re.fullmatch(r"Đã dừng giữ Max Speed \((\d+) chu kỳ\)\. BIOS vẫn giữ auto\.", msg)
    if match:
        return f"Stopped Max Speed hold ({match.group(1)} cycles). BIOS remains on auto."
    match = re.fullmatch(r"Dừng giữ Max Speed \((.*)\)\.", msg)
    if match:
        return f"Stopped Max Speed hold ({match.group(1)})."
    if msg.startswith("Không mở được phiên giữ Max Speed. "):
        return msg.replace("Không mở được phiên giữ Max Speed. ", "Could not open Max Speed hold session. ", 1)
    if msg.startswith("Phiên giữ Max Speed kết thúc không rõ xác nhận. "):
        return msg.replace("Phiên giữ Max Speed kết thúc không rõ xác nhận. ", "Max Speed hold session ended without valid acknowledgement. ", 1)
    if msg.startswith("Không đọc được telemetry:"):
        return msg.replace("Không đọc được telemetry:", "Failed to read telemetry:")
    if msg.startswith("Không lưu được cài đặt:"):
        return msg.replace("Không lưu được cài đặt:", "Could not save settings:")
    if msg.startswith("Không lưu được bản nháp:"):
        return msg.replace("Không lưu được bản nháp:", "Could not save draft:")
    if msg.startswith("Không mở được bản nháp:"):
        return msg.replace("Không mở được bản nháp:", "Could not open draft:")
    if msg.startswith("Không chạy được helper:"):
        return msg.replace("Không chạy được helper:", "Could not run helper:")
    if msg.startswith("Không chạy được LED helper:"):
        return msg.replace("Không chạy được LED helper:", "Could not run LED helper:")
    if msg.startswith("Không chạy được helper Max Speed:"):
        return msg.replace("Không chạy được helper Max Speed:", "Could not run Max Speed helper:")
    if msg.startswith("Đang yêu cầu profile "):
        prof = msg[len("Đang yêu cầu profile "):].rstrip("…")
        return f"Requesting profile {prof}…"
    if msg.startswith("Đã chọn ") and "; giữ nguyên chế độ đang dùng." in msg:
        mode = msg[len("Đã chọn "):msg.index("; giữ nguyên chế độ đang dùng.")]
        return f"Selected {mode}; preserving active mode."
    if msg.startswith("Đang áp dụng chế độ "):
        mode = msg[len("Đang áp dụng chế độ "):].rstrip("…")
        return f"Applying {mode} mode…"
    if msg.startswith("Chu kỳ làm mới: "):
        sec = msg[len("Chu kỳ làm mới: "):]
        return f"Refresh interval: {sec}"
    if msg.startswith("Đang ghi AWCC kênh "):
        m = re.search(r"kênh (\d+), raw (\d+)", msg)
        if m:
            return f"Writing AWCC channel {m.group(1)}, raw {m.group(2)}…"
    if msg.startswith("Mức yêu cầu · raw "):
        m = re.search(r"raw (\d+) · (.*)", msg)
        if m:
            phase = m.group(2)
            phase_en = {
                "đang chờ xác nhận": "awaiting confirmation",
                "đã xác nhận trong phiên": "confirmed in session",
                "chưa gửi": "pending send",
            }.get(phase, phase)
            return f"Requested · raw {m.group(1)} · {phase_en}"
    if msg.startswith("Đang nạp hiệu ứng "):
        m = re.search(r"Đang nạp hiệu ứng (.*) vào chip", msg)
        if m:
            return f"Flashing effect {m.group(1)} into hardware chip…"
    if msg.startswith("Đã nạp thành công hiệu ứng "):
        m = re.search(r"Đã nạp thành công hiệu ứng (.*) vào (.*) \(0% CPU\)\.", msg)
        if m:
            return f"Successfully flashed effect {m.group(1)} to {m.group(2)} (0% CPU)."
    if msg == "Đã áp dụng màu tĩnh cho vùng chọn (đồng thời giữ hiệu ứng trên các vùng khác).":
        return "Applied static color to selected region (preserving active effects on other regions)."
    if msg.startswith("Đã nạp hiệu ứng "):
        m = re.search(r"Đã nạp hiệu ứng (.*) vào (.*) thành công", msg)
        if m:
            return f"Successfully flashed effect {m.group(1)} to {m.group(2)}."
    if msg.startswith("Đã gửi thành công ") and " vùng đèn ra phần cứng" in msg:
        m = re.search(r"thành công (\d+) vùng đèn", msg)
        if m:
            return f"Successfully applied {m.group(1)} lighting zones to hardware."
    if msg.startswith("Đang đồng bộ theo hồ sơ: "):
        return msg.replace("Đang đồng bộ theo hồ sơ: ", "Syncing with profile: ")
    if msg.startswith("Đang truyền phát trực tiếp ("):
        return msg.replace("Đang truyền phát trực tiếp (", "Live streaming (")
    if msg.startswith("Đang chạy mô phỏng ("):
        return msg.replace("Đang chạy mô phỏng (", "Running simulation (")
    if msg.startswith("Đang chọn ") and " phần" in msg:
        m = re.search(r"Đang chọn (\d+) phần", msg)
        if m:
            c = int(m.group(1))
            return f"{c} {'parts' if c != 1 else 'part'} selected"
    if msg.startswith("Nạp vào "):
        target = msg[len("Nạp vào "):]
        target_en = {
            "Nút nguồn": "Power Button",
            "Logo Alien": "Alien Logo",
            "Bàn phím": "Keyboard",
            "Stadium": "Stadium Ring",
            "toàn bộ máy": "Entire System",
        }.get(target, target)
        return f"Flash to {target_en}"

    # Sentence replacement fallback
    res = msg
    for vi_str, en_str in MESSAGE_MAP_EN.items():
        if vi_str in res:
            res = res.replace(vi_str, en_str)
    return res


def format_duration(seconds: int | float, lang: str = "vi") -> str:
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    seconds_int = int(seconds)
    if seconds_int < 60:
        if lang == "en":
            return f"{seconds_int} second" if seconds_int == 1 else f"{seconds_int} seconds"
        return f"{seconds_int} giây"
    minutes = seconds_int // 60
    if lang == "en":
        return f"{minutes} minute" if minutes == 1 else f"{minutes} minutes"
    return f"{minutes} phút"
