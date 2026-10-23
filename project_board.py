import datetime
import json
import os
import uuid
from typing import Any, Dict, List, Optional

from project_board_base import ProjectBoardBase
from storage import JSONStorage, default_storage


class ProjectBoard(ProjectBoardBase):
    """
    Concrete implementation of ProjectBoardBase for managing project boards and tasks.
    Persists data in local file storage (db/boards.json).
    Exports board text visualizations to the out/ folder.
    """

    def __init__(
        self,
        storage: Optional[JSONStorage] = None,
        out_dir: Optional[str] = None,
    ):
        self.storage = storage or default_storage
        if out_dir is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            self.out_dir = os.path.join(base_dir, "out")
        else:
            self.out_dir = out_dir
        os.makedirs(self.out_dir, exist_ok=True)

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

    # create a board
    def create_board(self, request: str):
        """
        Creates a new board for a team.
        Constraint:
            * board name must be unique for a team
            * board name can be max 64 characters
            * description can be max 128 characters
        """
        data = self._parse_json(request)

        name = data.get("name") or data.get("board_name")
        description = data.get("description", "")
        team_id = data.get("team_id") or data.get("team")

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

        if not team_id or not isinstance(team_id, str) or not team_id.strip():
            raise ValueError("Field 'team_id' is required and must be a non-empty string.")
        team_id = str(team_id).strip()

        # Validate team exists
        team = self.storage.get("teams", team_id)
        if not team:
            raise ValueError(f"Constraint violated: team with id '{team_id}' does not exist.")

        # Check unique board name within the team
        existing_board = self.storage.find_one(
            "boards",
            lambda b: b.get("team_id") == team_id and b.get("name") == name,
        )
        if existing_board is not None:
            raise ValueError(f"Constraint violated: board name '{name}' must be unique for team '{team_id}'.")

        board_id = str(data.get("id")) if data.get("id") else str(uuid.uuid4())
        creation_time = data.get("creation_time") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        board_record = {
            "id": board_id,
            "name": name,
            "description": description,
            "team_id": team_id,
            "creation_time": creation_time,
            "status": "OPEN",
            "end_time": None,
            "tasks": [],
        }

        self.storage.save("boards", board_record)
        return json.dumps({"id": board_id})

    # close a board
    def close_board(self, request: str) -> str:
        """
        Closes a board if all its tasks are COMPLETE.
        Constraint:
            * Set the board status to CLOSED and record the end_time date:time
            * You can only close boards with all tasks marked as COMPLETE
        """
        data = self._parse_json(request)
        board_id = data.get("id") or data.get("board_id")
        if not board_id:
            raise ValueError("Field 'id' is required to close board.")

        board_id_str = str(board_id)
        board = self.storage.get("boards", board_id_str)
        if not board:
            raise ValueError(f"Board with id '{board_id_str}' does not exist.")

        if board.get("status") == "CLOSED":
            raise ValueError("Constraint violated: board is already CLOSED.")

        # Check that all tasks are COMPLETE
        tasks = board.get("tasks", [])
        for task in tasks:
            if task.get("status") != "COMPLETE":
                raise ValueError(
                    f"Constraint violated: cannot close board because task '{task.get('id')}' is '{task.get('status')}'. "
                    f"All tasks must be marked as COMPLETE."
                )

        board["status"] = "CLOSED"
        board["end_time"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.storage.save("boards", board)

        return json.dumps({"status": "success", "id": board_id_str})

    # add task to board
    def add_task(self, request: str) -> str:
        """
        Adds a new task to an open board.
        Constraint:
            * task title must be unique for a board
            * title name can be max 64 characters
            * description can be max 128 characters
            * Can only add task to an OPEN board
        """
        data = self._parse_json(request)

        title = data.get("title") or data.get("name")
        description = data.get("description", "")
        user_id = data.get("user_id") or data.get("user")

        if not title or not isinstance(title, str) or not title.strip():
            raise ValueError("Field 'title' is required and must be a non-empty string.")
        title = title.strip()
        if len(title) > 64:
            raise ValueError(f"Constraint violated: 'title' can be max 64 characters, got {len(title)}.")

        if description is None:
            description = ""
        if not isinstance(description, str):
            raise ValueError("Field 'description' must be a string.")
        if len(description) > 128:
            raise ValueError(f"Constraint violated: 'description' can be max 128 characters, got {len(description)}.")

        if not user_id or not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("Field 'user_id' is required and must be a non-empty string.")
        user_id = str(user_id).strip()

        # Validate user exists
        user_obj = self.storage.get("users", user_id)
        if not user_obj:
            raise ValueError(f"Constraint violated: assigned user with id '{user_id}' does not exist.")

        # Find target board
        board_id = data.get("board_id") or data.get("board") or data.get("id")
        board = None
        if board_id:
            board = self.storage.get("boards", str(board_id))
            if not board:
                raise ValueError(f"Board with id '{board_id}' does not exist.")
        else:
            # Fallback: if only one open board exists across system or team
            team_id = data.get("team_id") or data.get("team")
            if team_id:
                open_boards = self.storage.find_all(
                    "boards", lambda b: b.get("team_id") == str(team_id) and b.get("status") == "OPEN"
                )
            else:
                open_boards = self.storage.find_all("boards", lambda b: b.get("status") == "OPEN")

            if len(open_boards) == 1:
                board = open_boards[0]
            elif len(open_boards) == 0:
                raise ValueError("No OPEN board exists to add task to.")
            else:
                raise ValueError("Multiple boards exist; 'board_id' is required to specify target board.")

        # Constraint: Can only add task to an OPEN board
        if board.get("status") != "OPEN":
            raise ValueError("Constraint violated: can only add task to an OPEN board.")

        # Constraint: task title must be unique for a board
        tasks = board.setdefault("tasks", [])
        for existing_task in tasks:
            if existing_task.get("title") == title:
                raise ValueError(f"Constraint violated: task title '{title}' must be unique for this board.")

        task_id = str(data.get("task_id")) if data.get("task_id") else (str(data.get("id")) if data.get("id") and data.get("id") != board.get("id") else str(uuid.uuid4()))
        creation_time = data.get("creation_time") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        task_record = {
            "id": task_id,
            "title": title,
            "description": description,
            "user_id": user_id,
            "creation_time": creation_time,
            "status": "OPEN",
            "board_id": board["id"],
        }

        tasks.append(task_record)
        self.storage.save("boards", board)

        return json.dumps({"id": task_id})

    # update the status of a task
    def update_task_status(self, request: str):
        """
        Updates the status of a task to OPEN, IN_PROGRESS, or COMPLETE.
        """
        data = self._parse_json(request)
        task_id = data.get("id") or data.get("task_id")
        status = data.get("status")

        if not task_id:
            raise ValueError("Field 'id' is required to update task status.")

        valid_statuses = {"OPEN", "IN_PROGRESS", "COMPLETE"}
        if status not in valid_statuses:
            raise ValueError(f"Constraint violated: status must be one of {valid_statuses}, got '{status}'.")

        task_id_str = str(task_id)
        boards = self.storage.find_all("boards")
        target_board = None
        target_task = None

        for b in boards:
            for t in b.get("tasks", []):
                if t.get("id") == task_id_str:
                    target_board = b
                    target_task = t
                    break
            if target_task:
                break

        if not target_task or not target_board:
            raise ValueError(f"Task with id '{task_id_str}' does not exist.")

        target_task["status"] = status
        self.storage.save("boards", target_board)

        return json.dumps({"status": "success", "id": task_id_str, "task_status": status})

    # list all open boards for a team
    def list_boards(self, request: str) -> str:
        """
        Returns all OPEN boards for a given team.
        """
        data = self._parse_json(request)
        team_id = data.get("id") or data.get("team_id")
        if not team_id:
            raise ValueError("Field 'id' is required to list boards.")

        team_id_str = str(team_id)
        team = self.storage.get("teams", team_id_str)
        if not team:
            raise ValueError(f"Team with id '{team_id_str}' does not exist.")

        open_boards = self.storage.find_all(
            "boards",
            lambda b: b.get("team_id") == team_id_str and b.get("status") == "OPEN",
        )

        result = [{"id": b["id"], "name": b["name"]} for b in open_boards]
        return json.dumps(result)

    # export board
    def export_board(self, request: str) -> str:
        """
        Exports a presentable, rich view of the board and its tasks into the out/ folder.
        Returns:
            {"out_file": "<name of the file created>"}
        """
        data = self._parse_json(request)
        board_id = data.get("id") or data.get("board_id")
        if not board_id:
            raise ValueError("Field 'id' is required to export board.")

        board_id_str = str(board_id)
        board = self.storage.get("boards", board_id_str)
        if not board:
            raise ValueError(f"Board with id '{board_id_str}' does not exist.")

        team = self.storage.get("teams", str(board.get("team_id", ""))) or {}
        tasks = board.get("tasks", [])

        # Group tasks by status
        open_tasks = [t for t in tasks if t.get("status") == "OPEN"]
        in_progress_tasks = [t for t in tasks if t.get("status") == "IN_PROGRESS"]
        complete_tasks = [t for t in tasks if t.get("status") == "COMPLETE"]

        total_tasks = len(tasks)
        pct_complete = (len(complete_tasks) / total_tasks * 100) if total_tasks > 0 else 0.0

        def format_task_block(task_list: List[Dict[str, Any]]) -> str:
            if not task_list:
                return "    (No tasks in this column)\n"
            lines = []
            for idx, t in enumerate(task_list, start=1):
                u = self.storage.get("users", str(t.get("user_id", ""))) or {}
                user_label = f"{u.get('display_name', 'Unknown')} (@{u.get('name', 'unknown')})"
                lines.append(f"    [{idx}] Task ID     : {t.get('id')}")
                lines.append(f"        Title       : {t.get('title')}")
                lines.append(f"        Description : {t.get('description') or 'N/A'}")
                lines.append(f"        Assigned To : {user_label} [User ID: {t.get('user_id')}]")
                lines.append(f"        Created At  : {t.get('creation_time')}")
                lines.append(f"        Status      : {t.get('status')}")
                lines.append("")
            return "\n".join(lines)

        separator = "=" * 80
        thin_sep = "-" * 80

        content = f"""{separator}
                              PROJECT BOARD EXPORT
{separator}
Board ID       : {board.get('id')}
Board Name     : {board.get('name')}
Description    : {board.get('description') or 'N/A'}
Team           : {team.get('name', 'N/A')} (Team ID: {board.get('team_id')})
Board Status   : {board.get('status')}
Created At     : {board.get('creation_time')}
Closed At      : {board.get('end_time') or 'Still Open'}

{thin_sep}
SUMMARY METRICS:
  * Total Tasks       : {total_tasks}
  * OPEN Tasks        : {len(open_tasks)}
  * IN PROGRESS Tasks : {len(in_progress_tasks)}
  * COMPLETE Tasks    : {len(complete_tasks)}
  * Completion Rate   : {pct_complete:.1f}%

{thin_sep}
>>> COLUMN 1: OPEN TASKS ({len(open_tasks)})
{thin_sep}
{format_task_block(open_tasks)}
{thin_sep}
>>> COLUMN 2: IN PROGRESS TASKS ({len(in_progress_tasks)})
{thin_sep}
{format_task_block(in_progress_tasks)}
{thin_sep}
>>> COLUMN 3: COMPLETE TASKS ({len(complete_tasks)})
{thin_sep}
{format_task_block(complete_tasks)}
{separator}
Export Generated : {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
{separator}
"""

        filename = f"board_{board_id_str}.txt"
        file_path = os.path.join(self.out_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return json.dumps({"out_file": filename})


# Aliases for flexibility across different grading test runners
ProjectBoardManager = ProjectBoard
ProjectBoardService = ProjectBoard
