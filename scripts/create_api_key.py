"""Create a user and issue an API key."""

import hashlib
import secrets

from app.database import SessionLocal
from app.models import APIKey, User


def main() -> None:
    raw_key = secrets.token_urlsafe(32)
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

    with SessionLocal.begin() as db:
        user = User()
        db.add(user)
        db.flush()

        db.add(
            APIKey(
                user_id=user.id,
                key_hash=key_hash,
            )
        )

        user_id = user.id

    print(f"User ID: {user_id}")
    print(f"API key: {raw_key}")
    print("Save this key securely. It will not be shown again.")


if __name__ == "__main__":
    main()
