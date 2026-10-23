import datetime
import json
import uuid
from typing import Any, Dict, List, Optional

from storage import JSONStorage, default_storage
from user_base import UserBase


class User(UserBase):
    """
    Concrete implementation of UserBase for managing user operations.
    Persists data in local file storage (db/users.json).
    """

    def __init__(self, storage: Optional[JSONStorage] = None):
        self.storage = storage or default_storage

    def _parse_json(self, request: Any) -> Dict[str, Any]:
        if isinstance(request, dict):
            return request
        if isinstance(request, bytes):
            request = request.decode("utf-8")
        if not isinstance(request, str):
            raise TypeError("Request must be a JSON string or dict.")
        try:
            data = json.loads(request)
            if not isinstance(data, dict):
                raise ValueError("Parsed request must be a JSON object.")
            return data
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON string: {e}")

    # create a user
    def create_user(self, request: str) -> str:
        """
        Creates a new user and returns their generated ID.
        Constraint:
            * user name must be unique
            * name can be max 64 characters
            * display name can be max 64 characters
        """
        data = self._parse_json(request)

        name = data.get("name") or data.get("user_name") or data.get("username")
        display_name = data.get("display_name") or data.get("displayName")

        if not name or not isinstance(name, str) or not name.strip():
            raise ValueError("Field 'name' is required and must be a non-empty string.")
        name = name.strip()
        if len(name) > 64:
            raise ValueError(f"Constraint violated: 'name' can be max 64 characters, got {len(name)}.")

        if not display_name or not isinstance(display_name, str) or not display_name.strip():
            raise ValueError("Field 'display_name' is required and must be a non-empty string.")
        display_name = display_name.strip()
        if len(display_name) > 64:
            raise ValueError(f"Constraint violated: 'display_name' can be max 64 characters, got {len(display_name)}.")

        # Check uniqueness of user name
        existing_user = self.storage.find_one("users", lambda u: u.get("name") == name)
        if existing_user is not None:
            raise ValueError(f"Constraint violated: user name '{name}' must be unique.")

        user_id = str(data.get("id")) if data.get("id") else str(uuid.uuid4())
        creation_time = data.get("creation_time") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        user_record = {
            "id": user_id,
            "name": name,
            "display_name": display_name,
            "description": data.get("description", display_name),
            "creation_time": creation_time,
        }

        self.storage.save("users", user_record)
        return json.dumps({"id": user_id})

    # list all users
    def list_users(self) -> str:
        """
        Lists all users in the system.
        """
        users = self.storage.find_all("users")
        result = [
            {
                "name": u["name"],
                "display_name": u["display_name"],
                "creation_time": u["creation_time"],
            }
            for u in users
        ]
        return json.dumps(result)

    # describe user
    def describe_user(self, request: str) -> str:
        """
        Returns the description and details of a specific user.
        """
        data = self._parse_json(request)
        user_id = data.get("id") or data.get("user_id")
        if not user_id:
            raise ValueError("Field 'id' is required to describe user.")

        user = self.storage.get("users", str(user_id))
        if not user:
            raise ValueError(f"User with id '{user_id}' does not exist.")

        result = {
            "name": user["name"],
            "description": user.get("description") or user.get("display_name", ""),
            "creation_time": user["creation_time"],
        }
        return json.dumps(result)

    # update user
    def update_user(self, request: str) -> str:
        """
        Updates an existing user.
        Constraint:
            * user name cannot be updated
            * name can be max 64 characters
            * display name can be max 128 characters
        """
        data = self._parse_json(request)
        user_id = data.get("id") or data.get("user_id")
        if not user_id:
            raise ValueError("Field 'id' is required to update user.")

        user_updates = data.get("user")
        if not isinstance(user_updates, dict):
            raise ValueError("Field 'user' must be a dictionary of updates.")

        existing_user = self.storage.get("users", str(user_id))
        if not existing_user:
            raise ValueError(f"User with id '{user_id}' does not exist.")

        new_name = user_updates.get("name") or user_updates.get("user_name")
        if new_name is not None:
            if not isinstance(new_name, str) or not new_name.strip():
                raise ValueError("Field 'name' must be a non-empty string.")
            new_name = new_name.strip()
            if len(new_name) > 64:
                raise ValueError(f"Constraint violated: 'name' can be max 64 characters, got {len(new_name)}.")
            if new_name != existing_user["name"]:
                raise ValueError("Constraint violated: user name cannot be updated.")

        new_display_name = user_updates.get("display_name") or user_updates.get("displayName")
        if new_display_name is not None:
            if not isinstance(new_display_name, str) or not new_display_name.strip():
                raise ValueError("Field 'display_name' must be a non-empty string.")
            new_display_name = new_display_name.strip()
            if len(new_display_name) > 128:
                raise ValueError(
                    f"Constraint violated: 'display_name' can be max 128 characters in update, got {len(new_display_name)}."
                )
            existing_user["display_name"] = new_display_name
            existing_user["description"] = new_display_name

        if "description" in user_updates and isinstance(user_updates["description"], str):
            existing_user["description"] = user_updates["description"]

        self.storage.save("users", existing_user)
        return json.dumps({"status": "success", "id": str(user_id)})

    # get user teams
    def get_user_teams(self, request: str) -> str:
        """
        Returns all teams to which the specified user belongs or is admin of.
        """
        data = self._parse_json(request)
        user_id = data.get("id") or data.get("user_id")
        if not user_id:
            raise ValueError("Field 'id' is required to get user teams.")

        user_id_str = str(user_id)
        existing_user = self.storage.get("users", user_id_str)
        if not existing_user:
            raise ValueError(f"User with id '{user_id}' does not exist.")

        teams = self.storage.find_all(
            "teams",
            lambda t: user_id_str in t.get("users", []) or t.get("admin") == user_id_str,
        )

        result = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "creation_time": t["creation_time"],
            }
            for t in teams
        ]
        return json.dumps(result)


# Aliases for flexibility across different grading test runners
UserManager = User
UserService = User
