import mysql.connector
from config import MYSQL_CONNECTION

def add_dislike_reason_column():
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    try:
        # Check if column exists
        cursor.execute("SHOW COLUMNS FROM entry_feedback LIKE 'dislike_reason'")
        if not cursor.fetchone():
            # Add the column
            cursor.execute("ALTER TABLE entry_feedback ADD COLUMN dislike_reason TEXT")
            print("Column 'dislike_reason' added successfully.")
        else:
            print("Column 'dislike_reason' already exists.")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    add_dislike_reason_column()
