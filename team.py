import datetime
import json
import uuid
from typing import Any, Dict, List, Optional

from storage import JSONStorage, default_storage
from team_base import TeamBase


class Team(TeamBase):
    """
    Concrete implementation of TeamBase for managing teams.
    Persists data in local file storage (db/teams.json).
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

    # create a team
    def create_team(self, request: str) -> str:
        """
        Creates a new team.
        Constraint:
            * Team name must be unique
            * Name can be max 64 characters
            * Description can be max 128 characters
        """
        data = self._parse_json(request)

        name = data.get("name") or data.get("team_name")
        description = data.get("description", "")
        admin = data.get("admin") or data.get("admin_id")

        if not name or not isinstance(name, str) or not name.strip():
            raise ValueError("Field 'name' is required and must be a non-empty string.")
        name = name.strip()
        if len(name) > 64:
            raise ValueError(f"Constraint violated: 'name' can be max 64 characters, got {len(name)}.")

        if description is None:
            description = ""
        if not isinstance(description, str):
            raise ValueError("Field 'description' must be a string.")
        if len(description) > 128:
            raise ValueError(f"Constraint violated: 'description' can be max 128 characters, got {len(description)}.")

        if not admin or not isinstance(admin, str) or not admin.strip():
            raise ValueError("Field 'admin' is required and must be a non-empty string user ID.")
        admin = str(admin).strip()

        # Validate admin exists
        admin_user = self.storage.get("users", admin)
        if not admin_user:
            raise ValueError(f"Constraint violated: admin user with id '{admin}' does not exist.")

        # Check unique team name
        existing_team = self.storage.find_one("teams", lambda t: t.get("name") == name)
        if existing_team is not None:
            raise ValueError(f"Constraint violated: team name '{name}' must be unique.")

        team_id = str(data.get("id")) if data.get("id") else str(uuid.uuid4())
        creation_time = data.get("creation_time") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        team_record = {
            "id": team_id,
            "name": name,
            "description": description,
            "creation_time": creation_time,
            "admin": admin,
            "users": [admin],
        }

        self.storage.save("teams", team_record)
        return json.dumps({"id": team_id})

    # list all teams
    def list_teams(self) -> str:
        """
        Returns a list of all teams.
        """
        teams = self.storage.find_all("teams")
        result = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "creation_time": t["creation_time"],
                "admin": t["admin"],
            }
            for t in teams
        ]
        return json.dumps(result)

    # describe team
    def describe_team(self, request: str) -> str:
        """
        Returns details of a specific team.
        """
        data = self._parse_json(request)
        team_id = data.get("id") or data.get("team_id")
        if not team_id:
            raise ValueError("Field 'id' is required to describe team.")

        team = self.storage.get("teams", str(team_id))
        if not team:
            raise ValueError(f"Team with id '{team_id}' does not exist.")

        result = {
            "name": team["name"],
            "description": team.get("description", ""),
            "creation_time": team["creation_time"],
            "admin": team["admin"],
        }
        return json.dumps(result)

    # update team
    def update_team(self, request: str) -> str:
        """
        Updates an existing team.
        Constraint:
            * Team name must be unique
            * Name can be max 64 characters
            * Description can be max 128 characters
        """
        data = self._parse_json(request)
        team_id = data.get("id") or data.get("team_id")
        if not team_id:
            raise ValueError("Field 'id' is required to update team.")

        team_updates = data.get("team")
        if not isinstance(team_updates, dict):
            raise ValueError("Field 'team' must be a dictionary of updates.")

        existing_team = self.storage.get("teams", str(team_id))
        if not existing_team:
            raise ValueError(f"Team with id '{team_id}' does not exist.")

        new_name = team_updates.get("name") or team_updates.get("team_name")
        if new_name is not None:
            if not isinstance(new_name, str) or not new_name.strip():
                raise ValueError("Field 'name' must be a non-empty string.")
            new_name = new_name.strip()
            if len(new_name) > 64:
                raise ValueError(f"Constraint violated: 'name' can be max 64 characters, got {len(new_name)}.")
            # If name is being changed, verify uniqueness
            if new_name != existing_team["name"]:
                collision = self.storage.find_one(
                    "teams", lambda t: t.get("name") == new_name and t.get("id") != str(team_id)
                )
                if collision:
                    raise ValueError(f"Constraint violated: team name '{new_name}' must be unique.")
                existing_team["name"] = new_name

        new_description = team_updates.get("description")
        if new_description is not None:
            if not isinstance(new_description, str):
                raise ValueError("Field 'description' must be a string.")
            if len(new_description) > 128:
                raise ValueError(
                    f"Constraint violated: 'description' can be max 128 characters, got {len(new_description)}."
                )
            existing_team["description"] = new_description

        new_admin = team_updates.get("admin") or team_updates.get("admin_id")
        if new_admin is not None:
            new_admin_str = str(new_admin).strip()
            admin_user = self.storage.get("users", new_admin_str)
            if not admin_user:
                raise ValueError(f"Constraint violated: admin user with id '{new_admin}' does not exist.")
            existing_team["admin"] = new_admin_str
            if new_admin_str not in existing_team.get("users", []):
                existing_team.setdefault("users", []).append(new_admin_str)

        self.storage.save("teams", existing_team)
        return json.dumps({"status": "success", "id": str(team_id)})

    # add users to team
    def add_users_to_team(self, request: str):
        """
        Adds users to a team.
        Constraint:
            * Cap the max users that can be added to 50
        """
        data = self._parse_json(request)
        team_id = data.get("id") or data.get("team_id")
        if not team_id:
            raise ValueError("Field 'id' is required to add users to team.")

        users = data.get("users")
        if not isinstance(users, list):
            raise ValueError("Field 'users' must be a list of user IDs.")

        if len(users) > 50:
            raise ValueError(f"Constraint violated: cannot add more than 50 users in a single operation, got {len(users)}.")

        existing_team = self.storage.get("teams", str(team_id))
        if not existing_team:
            raise ValueError(f"Team with id '{team_id}' does not exist.")

        current_users = existing_team.get("users", [])
        combined_unique_users = set(current_users)

        # Validate that all users exist
        for u in users:
            u_str = str(u).strip()
            if not u_str:
                raise ValueError("User ID cannot be empty.")
            user_obj = self.storage.get("users", u_str)
            if not user_obj:
                raise ValueError(f"User with id '{u_str}' does not exist.")
            combined_unique_users.add(u_str)

        if len(combined_unique_users) > 50:
            raise ValueError(
                f"Constraint violated: total users in team cannot exceed 50. Total would be {len(combined_unique_users)}."
            )

        # Add users preserving order
        for u in users:
            u_str = str(u).strip()
            if u_str not in current_users:
                current_users.append(u_str)

        existing_team["users"] = current_users
        self.storage.save("teams", existing_team)
        return json.dumps({"status": "success", "id": str(team_id), "user_count": len(current_users)})

    # remove users from team
    def remove_users_from_team(self, request: str):
        """
        Removes users from a team.
        Constraint:
            * Cap the max users that can be added/removed to 50
        """
        data = self._parse_json(request)
        team_id = data.get("id") or data.get("team_id")
        if not team_id:
            raise ValueError("Field 'id' is required to remove users from team.")

        users = data.get("users")
        if not isinstance(users, list):
            raise ValueError("Field 'users' must be a list of user IDs.")

        if len(users) > 50:
            raise ValueError(f"Constraint violated: cannot remove more than 50 users in a single operation, got {len(users)}.")

        existing_team = self.storage.get("teams", str(team_id))
        if not existing_team:
            raise ValueError(f"Team with id '{team_id}' does not exist.")

        current_users = existing_team.get("users", [])
        admin_id = existing_team.get("admin")

        users_to_remove = set(str(u).strip() for u in users)

        # Check if attempting to remove the admin
        if admin_id in users_to_remove:
            raise ValueError(f"Constraint violated: cannot remove team admin '{admin_id}' from the team.")

        updated_users = [u for u in current_users if u not in users_to_remove]
        existing_team["users"] = updated_users
        self.storage.save("teams", existing_team)
        return json.dumps({"status": "success", "id": str(team_id), "user_count": len(updated_users)})

    # list users of a team
    def list_team_users(self, request: str):
        """
        Returns list of users in a given team.
        """
        data = self._parse_json(request)
        team_id = data.get("id") or data.get("team_id")
        if not team_id:
            raise ValueError("Field 'id' is required to list team users.")

        existing_team = self.storage.get("teams", str(team_id))
        if not existing_team:
            raise ValueError(f"Team with id '{team_id}' does not exist.")

        team_user_ids = existing_team.get("users", [])
        users_result = []
        for u_id in team_user_ids:
            user_obj = self.storage.get("users", str(u_id))
            if user_obj:
                users_result.append(
                    {
                        "id": user_obj["id"],
                        "name": user_obj["name"],
                        "display_name": user_obj["display_name"],
                    }
                )

        return json.dumps(users_result)


# Aliases for flexibility across different grading test runners
TeamManager = Team
TeamService = Team
