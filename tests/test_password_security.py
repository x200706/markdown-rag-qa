import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.auth_service import AuthService
from services.config_service import ConfigService
from services.errors import AppError
from services.password_service import hash_password, validate_password_hash, verify_password


class PasswordSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = "a-long-測試-password=  "
        cls.encoded = hash_password(cls.password)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "config.txt"
        self.service = ConfigService(self.path)

    def test_random_salt_and_roundtrip(self):
        self.assertNotEqual(self.encoded, hash_password(self.password))
        self.assertTrue(verify_password(self.password, self.encoded))
        self.assertFalse(verify_password(self.password.strip(), self.encoded))
        self.assertFalse(verify_password("wrong", self.encoded))
        self.assertFalse(verify_password(self.encoded, self.encoded))
        self.assertNotIn(self.password, self.encoded)
        self.assertFalse(verify_password("x" * 1025, self.encoded))

    def test_invalid_hashes_do_not_trigger_expensive_work(self):
        malformed = ["", "plaintext", self.encoded.replace("131072", "999999999999"), self.encoded.replace("131072", "16384"), self.encoded[:-1], self.encoded + "$extra"]
        with patch("services.password_service._derive") as derive:
            for encoded in malformed:
                with self.assertRaises(AppError):
                    validate_password_hash(encoded)
            derive.assert_not_called()

    def test_first_setup_and_reset(self):
        self.service.configure_admin("test-admin", self.password)
        config = self.service.load()
        self.assertTrue(AuthService(config).authenticate("test-admin", self.password))
        saved = self.path.read_text(encoding="utf-8")
        self.assertNotIn(self.password, saved)
        self.assertNotIn("ADMIN_PASSWORD=", saved)
        self.assertNotIn(config.admin_password_hash, repr(config))
        self.service.configure_admin("test-admin", "replacement-password")
        auth = AuthService(self.service.load())
        self.assertTrue(auth.authenticate("test-admin", "replacement-password"))
        self.assertFalse(auth.authenticate("test-admin", self.password))

    def test_default_credentials_until_configured(self):
        auth = AuthService(self.service.load_or_default())
        self.assertTrue(auth.uses_default_credentials())
        self.assertTrue(auth.authenticate("admin", "admin"))
        self.assertFalse(auth.authenticate("admin", "wrong"))
        self.assertFalse(self.path.exists())
        self.service.configure_admin("owner", self.password)
        auth = AuthService(self.service.load_or_default())
        self.assertFalse(auth.uses_default_credentials())
        self.assertFalse(auth.authenticate("admin", "admin"))
        self.assertTrue(auth.authenticate("owner", self.password))

    def test_default_credentials_never_replace_legacy_or_broken_configuration(self):
        for body in ["ADMIN_USERNAME=owner\nADMIN_PASSWORD=old-secret\n",
                     "ADMIN_PASSWORD_HASH=broken\n", "TOP_K=invalid\n", "UNKNOWN=value\n"]:
            self.path.write_text(body, encoding="utf-8")
            with self.assertRaises(AppError):
                self.service.load_or_default()
            self.assertEqual(self.path.read_text(encoding="utf-8"), body)

    def test_default_credentials_keep_other_settings(self):
        self.path.write_text("ADMIN_USERNAME=admin\nADMIN_PASSWORD_HASH=\nGEMINI_MODEL=test-model\nTOP_K=4\n", encoding="utf-8")
        config = self.service.load_or_default()
        self.assertEqual((config.model, config.top_k), ("test-model", 4))

    def test_setup_validation_does_not_write(self):
        for username, password in [("", self.password), ("bad\nUSER", self.password), ("admin", "short"), ("admin", "x" * 1025)]:
            with self.assertRaises(AppError):
                self.service.configure_admin(username, password)
            self.assertFalse(self.path.exists())

    def test_legacy_migration_preserves_credentials_and_settings(self):
        self.path.write_text("ADMIN_USERNAME=old-admin\nADMIN_PASSWORD=legacy=secret\nGEMINI_MODEL=models/custom\nTOP_K=4\nPORT=7888\n", encoding="utf-8")
        with self.assertRaisesRegex(AppError, "--migrate"):
            self.service.load()
        self.assertTrue(self.service.migrate_legacy_password())
        config = self.service.load()
        self.assertTrue(AuthService(config).authenticate("old-admin", "legacy=secret"))
        self.assertEqual((config.model, config.top_k, config.port), ("models/custom", 4, 7888))
        self.assertNotIn("legacy=secret", self.path.read_text(encoding="utf-8"))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        saved = self.path.read_bytes()
        self.assertFalse(self.service.migrate_legacy_password())
        self.assertEqual(self.path.read_bytes(), saved)

    def test_failed_migration_keeps_original(self):
        original = "ADMIN_USERNAME=admin\nADMIN_PASSWORD=legacy-secret\nTOP_K=0\n"
        self.path.write_text(original, encoding="utf-8")
        with self.assertRaises(AppError):
            self.service.migrate_legacy_password()
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
        self.path.write_text(original.replace("TOP_K=0", "TOP_K=4"), encoding="utf-8")
        original = self.path.read_bytes()
        with patch("services.config_service.os.replace", side_effect=PermissionError):
            with self.assertRaisesRegex(AppError, "寫入失敗"):
                self.service.migrate_legacy_password()
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_empty_template_and_mixed_credentials_rejected(self):
        self.path.write_text("ADMIN_USERNAME=admin\nADMIN_PASSWORD_HASH=\n", encoding="utf-8")
        with self.assertRaisesRegex(AppError, "setup_admin"):
            self.service.load()
        self.path.write_text(f"ADMIN_USERNAME=admin\nADMIN_PASSWORD=secret\nADMIN_PASSWORD_HASH={self.encoded}\n", encoding="utf-8")
        with self.assertRaises(AppError):
            self.service.migrate_legacy_password()

    def test_cli_uses_hidden_prompt_and_checks_confirmation(self):
        import setup_admin
        with patch("sys.argv", ["setup_admin.py"]), patch.object(setup_admin, "CONFIG_PATH", self.path), patch("builtins.input", return_value="test-admin"), patch.object(setup_admin.getpass, "getpass", side_effect=[self.password, self.password]), patch("builtins.print") as output:
            self.assertEqual(setup_admin.main(), 0)
        self.assertNotIn(self.password, str(output.call_args_list))
        saved = self.path.read_bytes()
        with patch("sys.argv", ["setup_admin.py"]), patch.object(setup_admin, "CONFIG_PATH", self.path), patch("builtins.input", return_value="test-admin"), patch.object(setup_admin.getpass, "getpass", side_effect=[self.password, "mismatch"]), patch("builtins.print"):
            self.assertEqual(setup_admin.main(), 1)
        self.assertEqual(self.path.read_bytes(), saved)


if __name__ == "__main__":
    unittest.main()
