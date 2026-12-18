import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import database
from domain import ValidationError, intervals_overlap, validate_booking
from security import hash_password, verify_password


class SecurityTests(unittest.TestCase):
    def test_password_hash_and_verify(self):
        value = hash_password("StrongPassword123!")
        self.assertNotEqual(value, "StrongPassword123!")
        self.assertTrue(verify_password("StrongPassword123!", value))
        self.assertFalse(verify_password("wrong-password", value))

    def test_short_password_is_rejected(self):
        with self.assertRaises(ValueError):
            hash_password("12345")


class BookingRulesTests(unittest.TestCase):
    def test_valid_booking(self):
        result = validate_booking("2026-12-19", "10:00", "11:00", "Планёрка команды", "5")
        self.assertEqual(result[1:3], ("10:00", "11:00"))

    def test_end_must_be_after_start(self):
        with self.assertRaises(ValidationError):
            validate_booking("2026-12-19", "11:00", "10:00", "Планёрка команды", "5")

    def test_working_hours(self):
        with self.assertRaises(ValidationError):
            validate_booking("2026-12-19", "08:30", "10:00", "Планёрка команды", "5")

    def test_adjacent_intervals_are_not_overlap(self):
        self.assertFalse(intervals_overlap("10:00", "11:00", "11:00", "12:00"))

    def test_real_overlap_is_detected(self):
        self.assertTrue(intervals_overlap("10:00", "11:00", "10:30", "11:30"))


class DatabaseIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = database.DB_PATH
        database.DB_PATH = Path(self.tmp.name) / "test.db"
        with patch.dict("os.environ", {"WORKPLACE_ADMIN_PASSWORD": ""}):
            self.bootstrap_credentials = database.init_db()

    def tearDown(self):
        database.DB_PATH = self.old_path
        self.tmp.cleanup()

    def test_bootstrap_admin_password_is_random_and_only_stored_as_hash(self):
        self.assertIsNotNone(self.bootstrap_credentials)
        email, temporary_password = self.bootstrap_credentials
        self.assertEqual(email, "admin@workplace.local")
        self.assertGreaterEqual(len(temporary_password), 12)
        with database.connection() as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE email=?", (email,)).fetchone()
        self.assertNotEqual(row["password_hash"], temporary_password)
        self.assertTrue(verify_password(temporary_password, row["password_hash"]))
        self.assertIsNone(database.init_db())

    def test_database_trigger_blocks_overlap(self):
        with database.connection() as conn:
            admin = conn.execute("SELECT id FROM users WHERE email='admin@workplace.local'").fetchone()[0]
            resource = conn.execute("SELECT id FROM resources LIMIT 1").fetchone()[0]
            conn.execute("INSERT INTO bookings(resource_id,user_id,title,booking_date,start_time,end_time) VALUES(?,?,?,?,?,?)",
                         (resource, admin, "Тестовая встреча", "2026-12-19", "10:00", "11:00"))
        with self.assertRaises(Exception) as context:
            with database.connection() as conn:
                admin = conn.execute("SELECT id FROM users WHERE email='admin@workplace.local'").fetchone()[0]
                resource = conn.execute("SELECT id FROM resources LIMIT 1").fetchone()[0]
                conn.execute("INSERT INTO bookings(resource_id,user_id,title,booking_date,start_time,end_time) VALUES(?,?,?,?,?,?)",
                             (resource, admin, "Конфликтующая встреча", "2026-12-19", "10:30", "11:30"))
        self.assertIn("booking_conflict", str(context.exception))

    def test_adjacent_bookings_are_allowed_by_database(self):
        with database.connection() as conn:
            admin = conn.execute("SELECT id FROM users WHERE email='admin@workplace.local'").fetchone()[0]
            resource = conn.execute("SELECT id FROM resources LIMIT 1").fetchone()[0]
            conn.execute("INSERT INTO bookings(resource_id,user_id,title,booking_date,start_time,end_time) VALUES(?,?,?,?,?,?)",
                         (resource, admin, "Первая встреча", "2026-12-19", "10:00", "11:00"))
            conn.execute("INSERT INTO bookings(resource_id,user_id,title,booking_date,start_time,end_time) VALUES(?,?,?,?,?,?)",
                         (resource, admin, "Вторая встреча", "2026-12-19", "11:00", "12:00"))
            count = conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
