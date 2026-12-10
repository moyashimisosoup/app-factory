import unittest
from unittest.mock import patch
try:
    import windows_fixed_setup as fixed
except ModuleNotFoundError as e:
    if e.name not in ("tkinter","_tkinter"):
        raise
    fixed=None

@unittest.skipIf(fixed is None,"Tk unavailable")
class InAppUpdateTests(unittest.TestCase):
    def test_only_reserved_exit_requests_update(self):
        for code in (0,1,2,73,44880,44882):
            with patch.object(fixed.install,"launch",return_value=code) as launch:
                self.assertEqual(fixed.launch_or_request_update("p","pin","root"),code)
                launch.assert_called_once_with("p","pin","root",confirm_launch=True)
        with patch.object(fixed.install,"launch",return_value=fixed.UPDATE_REQUEST_EXIT):
            self.assertIsNone(fixed.launch_or_request_update("p","pin","root"))
    def test_failed_verification_not_update(self):
        with patch.object(fixed.install,"launch",side_effect=ValueError("invalid signature")):
            with self.assertRaises(ValueError):
                fixed.launch_or_request_update("p","pin","root")

if __name__=="__main__":
    unittest.main()
