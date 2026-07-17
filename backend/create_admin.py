"""
One-off CLI to create an admin account.

Usage:
    python create_admin.py <username> <password>
"""
import sys
from app.database import SessionLocal, Base, engine
from app.models.admin import Admin
from app.services.security import hash_value


def main():
    if len(sys.argv) != 3:
        print("Usage: python create_admin.py <username> <password>")
        sys.exit(1)

    username, password = sys.argv[1], sys.argv[2]
    if len(password) < 8:
        print("Password must be at least 8 characters")
        sys.exit(1)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Admin).filter(Admin.username == username).first():
            print(f"Admin '{username}' already exists")
            sys.exit(1)
        admin = Admin(username=username, password_hash=hash_value(password))
        db.add(admin)
        db.commit()
        print(f"Admin '{username}' created successfully")
    finally:
        db.close()


if __name__ == "__main__":
    main()
