from Crypto.Cipher import DES
from Crypto.Util.Padding import pad, unpad
import base64

# Fixed key (must be 8 bytes for DES)
KEY = b"GOGOLD13"

# Fixed IV (must be 8 bytes)
IV = bytes([0x11, 0x22, 0x33, 0x45, 0x55, 0x66, 0x77, 0x88])


def encrypt(plain_text: str) -> str:
    try:
        cipher = DES.new(KEY, DES.MODE_CBC, IV)
        data = plain_text.encode("utf-8")
        padded_data = pad(data, DES.block_size)
        encrypted_bytes = cipher.encrypt(padded_data)
        return base64.b64encode(encrypted_bytes).decode("utf-8")
    except Exception as e:
        return ""


def decrypt(cipher_text: str) -> str:
    try:
        # Try new method first (with pad/unpad)
        encrypted_bytes = base64.b64decode(cipher_text)
        cipher = DES.new(KEY, DES.MODE_CBC, IV)
        decrypted_padded = cipher.decrypt(encrypted_bytes)
        decrypted = unpad(decrypted_padded, DES.block_size)
        return decrypted.decode("utf-8")
    except Exception as e:
        # Fallback to old method
        try:
            encrypted_bytes = base64.b64decode(cipher_text)
            cipher = DES.new(KEY, DES.MODE_CBC, IV)
            decrypted = cipher.decrypt(encrypted_bytes)
            # Remove padding (spaces)
            decrypted = decrypted.rstrip(b' ')
            # Base64 decode back to original text
            return base64.b64decode(decrypted).decode("utf-8")
        except Exception as e2:
            return ""


# # Example usage
# if __name__ == "__main__":
#     text = "Amol@123"
#     encrypted = encrypt(text)
#     print("Encrypted test:", encrypted)
#     print("DB Encrypted test value: 66v4ngk+WqdtZPbIhPV0Ng==")
#     decrypted = decrypt('66v4ngk+WqdtZPbIhPV0Ng==')
#     print("Decrypted db:", decrypted)
#     decrypted = decrypt(encrypted)
#     print("Decrypted test:", decrypted)
