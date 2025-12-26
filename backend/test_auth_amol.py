import unittest
from auth import db

class TestUserAuthentication(unittest.TestCase):
    def test_amol_shinde_auth(self):
        username = "amol.shinde@antraweb.co.in"
        password = "Amol@123"
        result = db.authenticate_user(username, password)
        print(f"Authentication result for {username}: {result}")
        self.assertTrue(result, f"Authentication failed for {username}")

if __name__ == "__main__":
    unittest.main()
