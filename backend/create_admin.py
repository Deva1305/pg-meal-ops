import getpass

import mysql.connector
from werkzeug.security import generate_password_hash

from config import DB_CONFIG


def main():
    full_name = input("Admin full name: ").strip()
    username = input("Admin username: ").strip()
    password = getpass.getpass("Admin password: ")
    password_confirm = getpass.getpass("Confirm password: ")

    if not full_name or not username or not password:
        raise SystemExit("Full name, username, and password are required.")
    if password != password_confirm:
        raise SystemExit("Passwords do not match.")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters.")

    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor()
    try:
        cursor.execute("""
            INSERT INTO users (full_name, username, password_hash, role, status)
            VALUES (%s, %s, %s, 'ADMIN', 'ACTIVE')
        """, (full_name, username, generate_password_hash(password)))
        connection.commit()
        print("Admin account created securely.")
    except mysql.connector.IntegrityError:
        raise SystemExit("That username already exists.")
    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    main()
