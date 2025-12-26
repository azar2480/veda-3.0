import mysql.connector
from config import MYSQL_CONNECTION, FRONTEND_URL
from .crypto_utils import encrypt, decrypt
from datetime import datetime, timedelta
import jwt
from .jwt_utils import SECRET_KEY, ALGORITHM
from zepto_email import ZeptoEmail
import logger
#from .jwt_utils import SECRET_KEY, ALGORITHM
from zepto_email import ZeptoEmail

# Get all users with their roles
def get_all_users_with_roles():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = '''
        SELECT u.id, u.email, u.user_name,
               CASE MAX(CASE
                   WHEN ur.role_name = 'Admin' THEN 4
                   WHEN ur.role_name = 'Domain Expert' THEN 3
                   WHEN ur.role_name = 'Test Engineer' THEN 2
                   ELSE 1
               END)
                   WHEN 4 THEN 'Admin'
                   WHEN 3 THEN 'Domain Expert'
                   WHEN 2 THEN 'Test Engineer'
                   ELSE 'User'
               END as role
        FROM users u
        LEFT JOIN user_role_assignments ura ON u.id = ura.user_id
        LEFT JOIN user_roles ur ON ura.role_id = ur.id
        WHERE u.is_active = b'1'
        GROUP BY u.id, u.email, u.user_name
        ORDER BY u.id
    '''
    try:
        cursor.execute(query)
        users = cursor.fetchall()
        # Role is already handled by the CASE statement in SQL
        return users
    except Exception as e:
        print(f"Error fetching users with roles: {e}")
        return []
    finally:
        cursor.close()
        conn.close()

# Update user role assignment
def update_user_role(user_id, role_id, assigned_by_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    # Set previous assignments to not Done
    cursor.execute("DELETE FROM user_role_assignments  WHERE user_id=%s", (user_id,))
    query = '''
        INSERT INTO user_role_assignments (user_id, role_id, assigned_by_id, status)
        VALUES (%s, %s, %s, 'Done')
    '''
    try:
        cursor.execute(query, (user_id, role_id, assigned_by_id))
        conn.commit()
        return True
    except Exception as e:
        print(f"Error updating user role: {e}")
        return False
    finally:
        cursor.close()
        conn.close()


# Helper to get DB connection

def get_db_connection():
    return mysql.connector.connect(**MYSQL_CONNECTION)

# User signup

def create_user(user_name, email, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    print(f"Encrypting password for user {user_name}: {password}")
    encrypted_password = encrypt(password)
    print(f"Encrypted password: {encrypted_password}")
    query = """
        INSERT INTO users (user_name, email, password, is_email_verified, is_active, is_verification_email_sent)
        VALUES (%s, %s, %s, b'0', b'1', b'0')
    """
    try:
        cursor.execute(query, (user_name, email, encrypted_password))
        conn.commit()
        return cursor.lastrowid
    except mysql.connector.Error as err:
        return None
    finally:
        cursor.close()
        conn.close()

# User login

def authenticate_user(email, password):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = '''
        SELECT u.*, ur.role_name as role, ur.id as role_id
        FROM users u
        LEFT JOIN user_role_assignments ura ON u.id = ura.user_id 
        LEFT JOIN user_roles ur ON ura.role_id = ur.id
        WHERE u.email = %s AND u.is_active = b'1'
    '''
    try:
        cursor.execute(query, (email,))
        results = cursor.fetchall()
        if results:
            user = results[0]
            # Log login attempt
            logger.log_info(f"Login attempt for user: {email}, user_id: {user['id']}")
            logger.log_info(f"Password entered length: {len(password)}")
            
            # Decrypt stored password and compare
            try:
                decrypted_password = decrypt(user['password']).strip()
                logger.log_info(f"Decrypted password length: {len(decrypted_password)}")
                logger.log_info(f"Password comparison result: {decrypted_password == password}")
                
                if decrypted_password == password:
                    logger.log_info(f"Login successful for user: {email} (decrypted password match)")
                    return user
                elif user['password'] == password:
                    logger.log_info(f"Login successful for user: {email} (plain password match)")
                    return user
                else:
                    logger.log_info(f"Login failed for user: {email} (password mismatch)")
                    return None
            except Exception as decrypt_error:
                logger.log(f"Password decryption error for user {email}: {str(decrypt_error)}")
                return None
        else:
            logger.log_info(f"Login failed for user: {email} (user not found or inactive)")
            return None
    except Exception as e:
        logger.log(f"Database error during authentication for user {email}: {str(e)}")
        return None
    finally:
        cursor.close()
        conn.close()

def log_user_activity(user_id, target_id, action, description, user_agent, ip_address):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
        INSERT INTO user_activity_logs (user_id, target_id, action, description, user_agent, ip_address)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    cursor.execute(query, (user_id, target_id, action, description, user_agent, ip_address))
    conn.commit()
    cursor.close()
    conn.close()

def is_email_account_exist(email):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = "SELECT id FROM users WHERE email = %s"
    cursor.execute(query, (email,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result is not None

def is_email_verified(email):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = "SELECT is_email_verified FROM users WHERE email = %s"
    cursor.execute(query, (email,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result and result[0] == 1

def get_user_id_by_email(email):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = "SELECT id FROM users WHERE email = %s"
    cursor.execute(query, (email,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result[0] if result else 0

def send_email_verification_email(user_id, email, root_url):
    # Generate token
    token = jwt.encode({"user_id": user_id, "exp": datetime.utcnow() + timedelta(hours=1)}, SECRET_KEY, algorithm=ALGORITHM)
    verification_link = f"{root_url}/verify-email?token={token}"
    print(f"[send_email_verification_email] Verification link: {verification_link}")
    html_body = """
<div style="max-width: 480px; margin: 40px auto; background-color: #ffffff; padding: 32px; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.05);">

    <div style="text-align: center;">
        <h2 style="color: #2c2c2c; margin-bottom: 8px;">Welcome to <span style="color: #333;">Veda</span></h2>
        <p style="font-size: 16px; color: #555;">Thanks for signing up!</p>
    </div>

    <div style="margin-top: 24px; font-size: 15px; line-height: 1.6; color: #444;">
        <p>You&#39;re receiving this email because you recently signed up for a Veda account.</p>
        <p>To complete your registration and start using our platform, please confirm your email address by clicking the button below:</p>
    </div>

    <div style="text-align: center; margin: 30px 0;margin-bottom:5px">
        <a href="{verification_link}" style="background-color: #2c2c2c; color: #fff; padding: 12px 28px; font-size: 15px; font-weight: bold; border-radius: 24px; text-decoration: none; display: inline-block;">
            Confirm Email
        </a>
    </div>

    <div style="font-size: 14px; line-height: 1.6; color: #444; text-align: center;font-style:italic">
        <p>(This link will expire in 1 hour.)</p>
    </div>

    <div style="font-size: 14px; color: #666;">
        <p>If you didn&#39;t create an account, you can safely ignore this email.</p>
    </div>

    <div style="margin-top: 32px; color: #444; font-size: 14px;">
        <p>Thanks,</p>
        <p style="font-weight: bold;">The AntraGPT Team</p>
    </div>

</div>
""".format(verification_link=verification_link)
    success = ZeptoEmail.send("Email Verification - Veda", html_body, [email])
    if success:
        # Update is_verification_email_sent
        conn = get_db_connection()
        cursor = conn.cursor()
        query = "UPDATE users SET is_verification_email_sent = b'1' WHERE id = %s"
        cursor.execute(query, (user_id,))
        conn.commit()
        cursor.close()
        conn.close()
        # Log activity
        try:
            log_user_activity(user_id, None, "email_verification_sent", f"Verification email sent for {email}", None, None)
        except Exception as e:
            print(f"Failed to log activity: {e}")
    return success

def update_password(user_id, new_password):
    conn = get_db_connection()
    cursor = conn.cursor()
    encrypted_password = encrypt(new_password)
    query = "UPDATE users SET password = %s WHERE id = %s"
    cursor.execute(query, (encrypted_password, user_id))
    conn.commit()
    cursor.close()
    conn.close()

def send_reset_password_email(email, root_url):
    print(f"Sending reset email to: {email}")
    user_id = get_user_id_by_email(email)
    print(f"User ID: {user_id}")
    if not user_id:
        print("User not found")
        return False
    # Generate token
    token = jwt.encode({"user_id": user_id, "exp": datetime.utcnow() + timedelta(hours=1)}, SECRET_KEY, algorithm=ALGORITHM)
    print(f"Token generated: {token[:20]}...")
    reset_link = f"{root_url}/reset-password?token={token}"
    print(f"[send_reset_password_email] Reset link: {reset_link}")
    html_body = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Forgot Password</title>
</head>
<body style="margin:0; padding:0;  font-family:Arial, sans-serif;">

    <div style="max-width:600px; margin:30px auto;border:1px solid lightgray; background-color:#ffffff; padding:40px; border-radius:8px; box-shadow:0 2px 8px rgba(0,0,0,0.1);">
        
        <div style="text-align:center; margin-bottom:20px;">
            <h2 style="margin:0; color:#333333;">Reset Your Password</h2>
        </div>

        <div style="font-size:16px; color:#555555; line-height:1.5; margin-bottom:30px;">
            <p style="margin:0;">Hi User,</p>
            <p style="margin-top:10px;">
                We received a request to reset your password. Click the button below to reset it. If you didn&#39;t make this request, please ignore this email.
            </p>
        </div>

        <div style="text-align:center; margin-bottom:30px;">
            <a href="{reset_link}"
               style="display:inline-block; padding:12px 24px; background-color:#2c2c2c; color:#ffffff; text-decoration:none; border-radius:6px; font-size:16px;">
               Reset Password
            </a>
        </div>

    

    </div>

</body>
</html>
""".format(reset_link=reset_link)
    print("HTML body prepared")
    success = ZeptoEmail.send("Reset Your Password - Veda", html_body, [email])
    print(f"ZeptoEmail.send result: {success}")
    if success:
        # Log activity
        try:
            log_user_activity(user_id, None, "forgot_password", f"Reset password email sent for {email}", None, None)
            print("Activity logged")
        except Exception as e:
            print(f"Failed to log activity: {e}")
    return success

def store_refresh_token(user_id: int, token: str, expires_at: datetime):
    from .jwt_utils import hash_token
    hashed_token = hash_token(token)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
        (user_id, hashed_token, expires_at)
    )
    conn.commit()
    cursor.close()
    conn.close()

def validate_refresh_token(user_id: int, token: str) -> bool:
    from .jwt_utils import hash_token
    hashed_token = hash_token(token)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT 1 FROM refresh_tokens WHERE user_id = %s AND token_hash = %s AND expires_at > NOW()",
        (user_id, hashed_token)
    )
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result is not None

def revoke_refresh_tokens(user_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM refresh_tokens WHERE user_id = %s", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
