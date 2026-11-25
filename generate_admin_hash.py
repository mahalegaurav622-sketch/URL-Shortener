from werkzeug.security import generate_password_hash, check_password_hash
from getpass import getpass

password = getpass("Enter NEW admin password: ")
confirm = getpass("Confirm NEW admin password: ")

if password != confirm:
    print("ERROR: Passwords do not match!")

elif not password:
    print("ERROR: Password cannot be empty!")

else:
    new_hash = generate_password_hash(password, method="scrypt")

    result = check_password_hash(new_hash, password)

    print("\nPASSWORD MATCH:", result)

    if result:
        print("\nNEW HASH:")
        print(new_hash)

input("\nPress Enter to close...")
