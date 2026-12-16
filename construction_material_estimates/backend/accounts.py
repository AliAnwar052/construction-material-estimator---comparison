"""User accounts: sign up, log in / out, change password (passwords are salted + hashed)."""
from backend.errors import AuthError, DuplicateError, ValidationError
from backend.models import User
from backend.storage import ActivityLog, UserRepository
from backend.utils import (hash_password, validate_password, validate_username, verify_password)


class AccountManager:
    def __init__(self, users: UserRepository, activity: ActivityLog):
        self.users, self.activity = users, activity
        self.current = None

    def signup(self, username, password, confirm, full_name="") -> User:
        username = validate_username(username)
        validate_password(password)
        if password != confirm:
            raise ValidationError("Passwords do not match.")
        if self.users.find(username):
            raise DuplicateError("That username is already taken.")
        salt, digest = hash_password(password)
        user = User(username, str(full_name).strip() or username, salt, digest)
        self.users.add(user)
        self.activity.add(username, "Signed up")
        return user

    def login(self, username, password) -> User:
        user = self.users.find(str(username).strip().lower())
        if user is None or not verify_password(str(password), user.salt, user.password_hash):
            raise AuthError("Wrong username or password.")
        self.current = user
        self.activity.add(user.username, "Logged in")
        return user

    def logout(self) -> None:
        if self.current:
            self.activity.add(self.current.username, "Logged out")
        self.current = None

    def require_login(self) -> User:
        if self.current is None:
            raise AuthError("Please log in first.")
        return self.current

    def change_password(self, old, new, confirm) -> None:
        user = self.require_login()
        if not verify_password(str(old), user.salt, user.password_hash):
            raise AuthError("Current password is wrong.")
        validate_password(new)
        if new != confirm:
            raise ValidationError("New passwords do not match.")
        if new == old:
            raise ValidationError("New password must be different from the old one.")
        user.salt, user.password_hash = hash_password(new)
        self.users.update(user)
        self.activity.add(user.username, "Changed password")
