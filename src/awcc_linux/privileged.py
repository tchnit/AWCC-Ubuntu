from __future__ import annotations

import json
import os
import stat
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from gi.repository import GLib

from .profile_control import SAFE_PROFILES
from .helper_integrity import helper_payload_reason
from .profile_recovery import PLATFORM_TO_DAEMON


HELPER_PATH = Path("/usr/libexec/awcc-profile-helper")
HELPER_TIMEOUT = 75


@dataclass(frozen=True, slots=True)
class ClientResult:
    ok: bool
    message: str
    final_profile: str | None = None
    applied_regions: tuple[str, ...] = ()


class ProfileClient:
    def __init__(self, helper_path: Path = HELPER_PATH) -> None:
        self.helper_path = helper_path
        self.busy = False

    @property
    def available(self) -> bool:
        return self.unavailable_reason is None

    @property
    def unavailable_reason(self) -> str | None:
        try:
            metadata = self.helper_path.lstat()
        except OSError:
            return "Privileged helper chưa khả dụng hoặc quyền file không hợp lệ."
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0
                or metadata.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
                or not os.access(self.helper_path, os.X_OK)):
            return "Privileged helper chưa khả dụng hoặc quyền file không hợp lệ."
        return helper_payload_reason()

    def set_profile(
        self,
        profile: str,
        callback: Callable[[ClientResult], None],
        *, via_ppd: bool = False,
    ) -> bool:
        if self.busy:
            return False
        if profile not in (PLATFORM_TO_DAEMON if via_ppd else SAFE_PROFILES):
            callback(ClientResult(False, "Profile không được ứng dụng cho phép."))
            return False
        if not self.available:
            callback(ClientResult(False, self.unavailable_reason))
            return False

        self.busy = True

        def worker() -> None:
            try:
                child = subprocess.Popen(
                    ["pkexec", str(self.helper_path), "set-power-profile" if via_ppd else "set-profile", profile],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                    start_new_session=True,
                )
                try:
                    output, errors = child.communicate(timeout=HELPER_TIMEOUT)
                except subprocess.TimeoutExpired:
                    # The helper owns recovery. Keep busy until its final result, without killing it.
                    GLib.idle_add(callback, ClientResult(False, "Helper quá thời gian chờ; vẫn đang theo dõi phục hồi, chưa cho phép thao tác mới."))
                    threading.Thread(target=observe, args=(child,), name="awcc-profile-recovery", daemon=True).start()
                    return
                result = self._parse_result(subprocess.CompletedProcess(child.args, child.returncode, output, errors), profile)
            except OSError as exc:
                result = ClientResult(False, f"Không chạy được helper: {exc}")
            GLib.idle_add(self._finish, callback, result)

        def observe(child):
            try:
                output, errors = child.communicate()
                result = self._parse_result(subprocess.CompletedProcess(child.args, child.returncode, output, errors), profile)
            except OSError as exc:
                result = ClientResult(False, f"Không đọc được kết quả phục hồi: {exc}")
            GLib.idle_add(self._finish, callback, result)

        threading.Thread(target=worker, name="awcc-profile-change", daemon=True).start()
        return True

    @staticmethod
    def _parse_result(completed: subprocess.CompletedProcess[str], requested: str | None = None) -> ClientResult:
        output = completed.stdout.strip()
        try:
            payload = json.loads(output)
            if not isinstance(payload, dict):
                raise TypeError("Helper payload must be an object")
        except (json.JSONDecodeError, TypeError):
            if completed.returncode in {126, 127}:
                return ClientResult(False, "Yêu cầu xác thực đã bị hủy.")
            detail = completed.stderr.strip() or output or f"exit {completed.returncode}"
            return ClientResult(False, f"Helper trả kết quả không hợp lệ: {detail}")
        if payload.get("ok") is True and requested is not None and (
                payload.get("requested") != requested or payload.get("final") != requested):
            return ClientResult(False, "Helper xác nhận sai profile; hãy kiểm tra trạng thái hiện tại.")
        return ClientResult(
            completed.returncode == 0 and payload.get("ok") is True,
            "Profile đã được đổi và giữ ổn định."
            if completed.returncode == 0 and payload.get("ok") is True
            else str(payload.get("error", "Không đổi được profile.")),
            payload.get("final"),
        )

    def _finish(self, callback: Callable[[ClientResult], None], result: ClientResult) -> bool:
        self.busy = False
        callback(result)
        return GLib.SOURCE_REMOVE
