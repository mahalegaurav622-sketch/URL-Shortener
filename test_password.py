from werkzeug.security import check_password_hash
from getpass import getpass

password_hash = input("Paste your password hash: ").strip()
password = getpass("Enter your original admin password: ")

try:
    result = check_password_hash(password_hash, password)
    print("\nPASSWORD MATCH:", result)
except Exception as e:
    print("\nERROR:", e)

input("\nPress Enter to close...")