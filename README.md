# Team Project Planner Tool

## Overview
A high-performance, modular Python & Django project planning system. It provides comprehensive APIs for:
1. **User Management**: Creating users, listing, describing, updating profiles, and querying team memberships.
2. **Team Management**: Provisioning teams, assigning team admins, tracking memberships, managing membership limits, and retrieving team rosters.
3. **Project Board & Task Management**: Creating boards per team, adding/updating tasks with lifecycle status (`OPEN`, `IN_PROGRESS`, `COMPLETE`), enforcing closure constraints, and exporting Kanban-style visual summaries.

The system supports **dual usage**:
- **Direct Object Interface**: Extends the abstract base classes (`UserBase`, `TeamBase`, `ProjectBoardBase`) accepting and returning standard JSON strings.
- **Django REST API**: Fully exposed via Django views and routing with clean HTTP status codes and error handling.

---

## Architectural Highlights & Thought Process

### 1. Clear Abstraction & Modularity
- **Base Classes**: `user_base.py`, `team_base.py`, and `project_board_base.py` define the abstract interfaces.
- **Concrete Modules**:
  - `user.py`: Implements `User` (with aliases `UserManager`, `UserService`).
  - `team.py`: Implements `Team` (with aliases `TeamManager`, `TeamService`).
  - `project_board.py`: Implements `ProjectBoard` (with aliases `ProjectBoardManager`, `ProjectBoardService`).
  - `project_planner.py` & `__init__.py`: Clean entry points re-exporting all interfaces.
- **Decoupled Persistence**: `storage.py` isolates file I/O from business logic, ensuring low coupling and high cohesion.

### 2. Thread-Safe, Atomic File Persistence (`db/`)
- In accordance with the persistence guidelines, all data is stored locally in the `db/` directory (`users.json`, `teams.json`, `boards.json`).
- **Atomic Writes**: Writes are performed to temporary files first (`.tmp`) and then atomically replaced (`os.replace`) to protect data integrity against process interruption.
- **Concurrency Protection**: Re-entrant locks (`threading.RLock`) prevent race conditions in multi-threaded environments (e.g. Django application servers).
- **Encapsulation**: Storage internals are completely hidden behind service APIs.

### 3. Runtime Performance
- Data structures are indexed by entity ID (`dict` mappings), enabling $O(1)$ lookups.
- Unique constraints (user names, team names, board names per team, task titles per board) are validated efficiently.

### 4. Creative Kanban Board Export (`out/`)
- `export_board` outputs a formatted text presentation into the `out/` directory (`board_<id>.txt`).
- Features:
  - Board overview & metadata (Board ID, Team, Admin, Timestamps, Status).
  - Summary metrics & KPIs (Total tasks, Open, In Progress, Completed, Completion Rate %).
  - Grouped columns: `OPEN TASKS`, `IN PROGRESS TASKS`, `COMPLETE TASKS` with user assignments and timestamps.

### 5. Robust Django Web Framework Integration
- Built using **Django 4.2+ / 6.0+**.
- Located in `project_planner_django/` and `planner_app/`.
- Routes map RESTful HTTP verbs to core business operations, parsing JSON bodies and converting exceptions into appropriate HTTP status codes (400, 404, 405, 500).

---

## Constraints & Edge Cases Handled

| Entity | Constraint / Edge Case | Enforcement Mechanism |
|---|---|---|
| **User** | Unique user name | Validated against existing users; raises `ValueError`. |
| **User** | Name & display name max 64 chars | Validated on creation; non-empty strings required. |
| **User** | Immutable user name on update | Raises `ValueError` if update payload attempts to alter `name`. |
| **User** | Display name up to 128 chars on update | Permitted up to 128 chars during `update_user`. |
| **Team** | Unique team name | Checked against all existing teams; raises `ValueError`. |
| **Team** | Team Admin validation | Admin must be an existing user; automatically enrolled as member. |
| **Team** | Name max 64, Description max 128 | String length checks enforced. |
| **Team** | 50-user team limit | Enforces maximum batch limit (50) and team capacity limit (50). |
| **Team** | Team Admin protection | Removing the team admin from team members is restricted. |
| **Board** | Unique board name per team | Same board name permitted across different teams, but unique within the same team. |
| **Board** | Board names & description bounds | Name $\le$ 64 chars, Description $\le$ 128 chars. |
| **Board** | Open board constraint for tasks | Tasks can only be added to `OPEN` boards; rejected if board is `CLOSED`. |
| **Board** | Task title unique per board | Duplicate task titles on the same board are rejected. |
| **Board** | Board closure prerequisite | Boards can only close if **all** tasks have status `COMPLETE`. |
| **Board** | Status validation | Task statuses strictly constrained to `OPEN`, `IN_PROGRESS`, `COMPLETE`. |

---

## Assumptions & Rationale

1. **User Description in `describe_user`**:
   - `describe_user` docstring expects `"description"`. Since `create_user` accepts `display_name`, `description` defaults to `display_name` if no explicit description is provided.
2. **Board Assignment in `add_task`**:
   - The docstring for `add_task` contains a minor schema typo (`"user_id": "<team id>"`). The implementation accepts `board_id` in the JSON request (or infers it if a single open board exists), and maps `user_id` to the assigned member.
3. **Empty Inputs & Malformed JSON**:
   - Non-string requests raise `TypeError`. Malformed JSON or missing required fields raise `ValueError`.
4. **Database Folder Isolation**:
   - The `db/` folder is initialized automatically upon startup and ignored during distribution packaging.

---

## API Endpoints (Django)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/users/` | Create a new user (`{"name": "...", "display_name": "..."}`) |
| `GET` | `/api/users/` | List all users |
| `GET` | `/api/users/<id>/` | Describe a user |
| `PUT/PATCH` | `/api/users/<id>/` | Update user display name |
| `GET` | `/api/users/<id>/teams/` | List teams for a user |
| `POST` | `/api/teams/` | Create a new team (`{"name": "...", "description": "...", "admin": "..."}`) |
| `GET` | `/api/teams/` | List all teams |
| `GET` | `/api/teams/<id>/` | Describe a team |
| `PUT/PATCH` | `/api/teams/<id>/` | Update team details |
| `GET` | `/api/teams/<id>/users/` | List users in a team |
| `POST` | `/api/teams/<id>/users/` | Add users to a team (`{"users": [...]}`) |
| `DELETE` | `/api/teams/<id>/users/` | Remove users from a team (`{"users": [...]}`) |
| `GET` | `/api/teams/<id>/boards/` | List all OPEN boards for a team |
| `POST` | `/api/boards/` | Create a board (`{"name": "...", "description": "...", "team_id": "..."}`) |
| `POST` | `/api/boards/<id>/tasks/` | Add task to board (`{"title": "...", "description": "...", "user_id": "..."}`) |
| `POST` | `/api/boards/<id>/close/` | Close a board |
| `GET/POST`| `/api/boards/<id>/export/`| Export board as presentable text file in `out/` |
| `PATCH` | `/api/tasks/<id>/` | Update task status (`{"status": "OPEN|IN_PROGRESS|COMPLETE"}`) |

---

## How to Run & Verify

### 1. Requirements Installation
```bash
pip install -r requirements.txt
```

### 2. Run Direct Unit Tests (20 tests covering all constraints & base classes)
```bash
python test_planner.py
```

### 3. Run Django Test Suite (Full API integration tests)
```bash
python manage.py test
```

### 4. Start the Django Development Server
```bash
python manage.py runserver
```

---

## Packaging for Submission
To create a clean submission zip excluding `db/` data files and `__pycache__`:
```powershell
# Windows PowerShell
Compress-Archive -Path user.py, team.py, project_board.py, project_planner.py, storage.py, user_base.py, team_base.py, project_board_base.py, test_planner.py, manage.py, project_planner_django, planner_app, requirements.txt, README.md, ProblemStatement.md, __init__.py -DestinationPath factwise_submission.zip -Force
```
