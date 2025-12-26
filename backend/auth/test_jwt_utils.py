from jwt_utils import create_access_token, decode_access_token
from datetime import timedelta

if __name__ == "__main__":
    # Example user data
    user_data = {"user_id": 1, "email": "test@antragpt.com"}

    # Create token
    token = create_access_token(user_data, expires_delta=timedelta(minutes=5))
    print("Generated JWT:", token)

    # Decode token
    decoded = decode_access_token(token)
    print("Decoded JWT payload:", decoded)