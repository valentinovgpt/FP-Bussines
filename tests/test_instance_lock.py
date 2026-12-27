import tempfile
import unittest
from pathlib import Path

from app.instance_lock import InstanceAlreadyRunning, InstanceLock


class InstanceLockTests(unittest.TestCase):
    def test_only_one_owner_at_a_time(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "worker.lock"
            first = InstanceLock(path)
            second = InstanceLock(path)
            first.acquire()
            try:
                with self.assertRaises(InstanceAlreadyRunning):
                    second.acquire()
            finally:
                first.release()
            second.acquire()
            second.release()

    def test_release_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lock = InstanceLock(Path(directory) / "worker.lock")
            lock.release()
            lock.acquire()
            lock.release()
            lock.release()


if __name__ == "__main__":
    unittest.main()
