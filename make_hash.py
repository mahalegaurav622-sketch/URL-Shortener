from werkzeug.security import generate_password_hash
from getpass import getpass

password = getpass("Create new admin password: ")

if len(password) < 8:
    print("Password must be at least 8 characters!")
else:
    password_hash = generate_password_hash(password)
    print("\nNew password hash:\n")
    print(password_hash)