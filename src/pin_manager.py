import hashlib
import hmac
import json
import os
import re
import secrets
import stat
import tempfile
import time
from pathlib import Path


PBKDF2_ITERATIONS = 600_000
SALT_SIZE = 32
PIN_LENGTH = 6
MAX_ATTEMPTS = 5
LOCKOUT_SECONDS = 30


class PinManager:
    def __init__(self):
        config_home = Path(
            os.environ.get(
                "XDG_CONFIG_HOME",
                Path.home() / ".config"
            )
        )

        self.config_dir = config_home / "linux-screen-time-protector"
        self.config_file = self.config_dir / "parent-pin.json"

        self._prepare_directory()

    def _prepare_directory(self):
        if self.config_dir.is_symlink():
            raise RuntimeError("Katalog konfiguracji nie może być dowiązaniem symbolicznym")

        self.config_dir.mkdir(parents=True, exist_ok=True)

        if self.config_dir.is_symlink():
            raise RuntimeError("Katalog konfiguracji nie może być dowiązaniem symbolicznym")

        os.chmod(self.config_dir, 0o700)

    def _read_data(self):
        if not self.config_file.exists():
            return {
                "configured": False,
                "failed_attempts": 0,
                "locked_until": 0
            }

        if self.config_file.is_symlink():
            raise RuntimeError("Plik PIN-u nie może być dowiązaniem symbolicznym")

        info = self.config_file.stat()

        if not stat.S_ISREG(info.st_mode):
            raise RuntimeError("Nieprawidłowy typ pliku PIN-u")

        if info.st_uid != os.getuid():
            raise RuntimeError("Plik PIN-u należy do innego użytkownika")

        if info.st_mode & 0o077:
            os.chmod(self.config_file, 0o600)

        with self.config_file.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise RuntimeError("Nieprawidłowa konfiguracja PIN-u")

        return data

    def _write_data(self, data):
        fd, temporary_name = tempfile.mkstemp(
            prefix=".parent-pin-",
            dir=self.config_dir
        )

        try:
            os.fchmod(fd, 0o600)

            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
                file.flush()
                os.fsync(file.fileno())

            os.replace(temporary_name, self.config_file)
            os.chmod(self.config_file, 0o600)

            directory_fd = os.open(self.config_dir, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)

        except Exception:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
            raise

    @staticmethod
    def _validate_pin(pin):
        if not isinstance(pin, str) or not re.fullmatch(r"[0-9]{6}", pin):
            raise ValueError("PIN musi składać się z dokładnie 6 cyfr")

    @staticmethod
    def _make_hash(pin, salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            pin.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS
        )

    def is_configured(self):
        return bool(self._read_data().get("configured", False))

    def set_pin(self, pin, confirmation):
        self._validate_pin(pin)
        self._validate_pin(confirmation)

        if not hmac.compare_digest(pin, confirmation):
            raise ValueError("Podane kody PIN nie są identyczne")

        if self.is_configured():
            raise RuntimeError("PIN został już skonfigurowany")

        salt = secrets.token_bytes(SALT_SIZE)
        pin_hash = self._make_hash(pin, salt)

        self._write_data({
            "configured": True,
            "algorithm": "PBKDF2-HMAC-SHA256",
            "iterations": PBKDF2_ITERATIONS,
            "salt": salt.hex(),
            "hash": pin_hash.hex(),
            "failed_attempts": 0,
            "locked_until": 0
        })

    def verify_pin(self, pin):
        self._validate_pin(pin)

        data = self._read_data()

        if not data.get("configured"):
            raise RuntimeError("PIN nie został jeszcze skonfigurowany")

        locked_until = float(data.get("locked_until", 0))
        now = time.time()

        if now < locked_until:
            remaining = int(locked_until - now + 0.999)
            raise RuntimeError(
                f"Zbyt wiele błędnych prób. Spróbuj ponownie za {remaining} s."
            )

        salt = bytes.fromhex(data["salt"])
        expected_hash = bytes.fromhex(data["hash"])
        actual_hash = self._make_hash(pin, salt)

        if hmac.compare_digest(actual_hash, expected_hash):
            data["failed_attempts"] = 0
            data["locked_until"] = 0
            self._write_data(data)
            return True

        attempts = int(data.get("failed_attempts", 0)) + 1
        data["failed_attempts"] = attempts

        if attempts >= MAX_ATTEMPTS:
            data["failed_attempts"] = 0
            data["locked_until"] = now + LOCKOUT_SECONDS

        self._write_data(data)
        return False

    def change_pin(self, current_pin, new_pin, confirmation):
        self._validate_pin(new_pin)
        self._validate_pin(confirmation)

        if not hmac.compare_digest(new_pin, confirmation):
            raise ValueError("Nowe kody PIN nie są identyczne")

        if not self.verify_pin(current_pin):
            raise ValueError("Aktualny PIN jest nieprawidłowy")

        salt = secrets.token_bytes(SALT_SIZE)
        pin_hash = self._make_hash(new_pin, salt)

        self._write_data({
            "configured": True,
            "algorithm": "PBKDF2-HMAC-SHA256",
            "iterations": PBKDF2_ITERATIONS,
            "salt": salt.hex(),
            "hash": pin_hash.hex(),
            "failed_attempts": 0,
            "locked_until": 0
        })
