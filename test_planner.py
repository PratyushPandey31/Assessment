import json
import os
import shutil
import tempfile
import unittest

from project_board import ProjectBoard
from storage import JSONStorage
from team import Team
from user import User


class TestProjectPlanner(unittest.TestCase):
    def setUp(self):
        # Create a dedicated temporary directory for test DB and OUT
        self.test_dir = tempfile.mkdtemp()
        self.db_dir = os.path.join(self.test_dir, "db")
        self.out_dir = os.path.join(self.test_dir, "out")
        os.makedirs(self.db_dir, exist_ok=True)
        os.makedirs(self.out_dir, exist_ok=True)

        self.storage = JSONStorage(db_dir=self.db_dir)
        self.user_service = User(storage=self.storage)
        self.team_service = Team(storage=self.storage)
        self.board_service = ProjectBoard(storage=self.storage, out_dir=self.out_dir)

    def tearDown(self):
        # Cleanup temporary files
        shutil.rmtree(self.test_dir, ignore_errors=True)

    # ------------------ USER TESTS ------------------

    def test_create_user_success(self):
        req = json.dumps({"name": "alice", "display_name": "Alice Wonderland"})
        res = json.loads(self.user_service.create_user(req))
        self.assertIn("id", res)
        self.assertTrue(len(res["id"]) > 0)

        # Verify listed
        users = json.loads(self.user_service.list_users())
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["name"], "alice")
        self.assertEqual(users[0]["display_name"], "Alice Wonderland")

    def test_create_user_duplicate_name_fails(self):
        req1 = json.dumps({"name": "bob", "display_name": "Bob Builder"})
        self.user_service.create_user(req1)
        req2 = json.dumps({"name": "bob", "display_name": "Another Bob"})
        with self.assertRaises(ValueError):
            self.user_service.create_user(req2)

    def test_create_user_name_max_64(self):
        long_name = "a" * 65
        req = json.dumps({"name": long_name, "display_name": "Long Name"})
        with self.assertRaises(ValueError):
            self.user_service.create_user(req)

    def test_create_user_display_name_max_64(self):
        long_display = "d" * 65
        req = json.dumps({"name": "validname", "display_name": long_display})
        with self.assertRaises(ValueError):
            self.user_service.create_user(req)

    def test_describe_user(self):
        req = json.dumps({"name": "charlie", "display_name": "Charlie Brown"})
        uid = json.loads(self.user_service.create_user(req))["id"]

        desc = json.loads(self.user_service.describe_user(json.dumps({"id": uid})))
        self.assertEqual(desc["name"], "charlie")
        self.assertEqual(desc["description"], "Charlie Brown")
        self.assertIn("creation_time", desc)

    def test_describe_user_not_found(self):
        with self.assertRaises(ValueError):
            self.user_service.describe_user(json.dumps({"id": "non-existent-user"}))

    def test_update_user_success(self):
        req = json.dumps({"name": "dave", "display_name": "Dave Original"})
        uid = json.loads(self.user_service.create_user(req))["id"]

        upd = json.dumps({"id": uid, "user": {"name": "dave", "display_name": "Dave Updated"}})
        self.user_service.update_user(upd)

        desc = json.loads(self.user_service.describe_user(json.dumps({"id": uid})))
        self.assertEqual(desc["description"], "Dave Updated")

    def test_update_user_name_cannot_be_updated(self):
        req = json.dumps({"name": "eve", "display_name": "Eve Original"})
        uid = json.loads(self.user_service.create_user(req))["id"]

        upd = json.dumps({"id": uid, "user": {"name": "eve_new", "display_name": "Eve Updated"}})
        with self.assertRaises(ValueError):
            self.user_service.update_user(upd)

    def test_update_user_display_name_max_128(self):
        req = json.dumps({"name": "frank", "display_name": "Frank"})
        uid = json.loads(self.user_service.create_user(req))["id"]

        valid_128 = "x" * 128
        upd = json.dumps({"id": uid, "user": {"name": "frank", "display_name": valid_128}})
        self.user_service.update_user(upd)

        invalid_129 = "x" * 129
        upd_invalid = json.dumps({"id": uid, "user": {"name": "frank", "display_name": invalid_129}})
        with self.assertRaises(ValueError):
            self.user_service.update_user(upd_invalid)

    # ------------------ TEAM TESTS ------------------

    def test_create_team_success(self):
        u_req = json.dumps({"name": "admin1", "display_name": "Admin One"})
        admin_id = json.loads(self.user_service.create_user(u_req))["id"]

        t_req = json.dumps(
            {"name": "AlphaTeam", "description": "Alpha team description", "admin": admin_id}
        )
        res = json.loads(self.team_service.create_team(t_req))
        self.assertIn("id", res)
        team_id = res["id"]

        desc = json.loads(self.team_service.describe_team(json.dumps({"id": team_id})))
        self.assertEqual(desc["name"], "AlphaTeam")
        self.assertEqual(desc["admin"], admin_id)

        # Admin should automatically be in team users
        users = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["id"], admin_id)

    def test_create_team_duplicate_name_fails(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "admin2", "display_name": "Admin Two"}))
        )["id"]
        t_req1 = json.dumps({"name": "BetaTeam", "description": "Desc", "admin": admin_id})
        self.team_service.create_team(t_req1)
        with self.assertRaises(ValueError):
            self.team_service.create_team(t_req1)

    def test_create_team_non_existent_admin_fails(self):
        t_req = json.dumps({"name": "GammaTeam", "description": "Desc", "admin": "ghost_admin"})
        with self.assertRaises(ValueError):
            self.team_service.create_team(t_req)

    def test_create_team_name_and_desc_constraints(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "admin3", "display_name": "Admin Three"}))
        )["id"]

        # Name > 64
        with self.assertRaises(ValueError):
            self.team_service.create_team(
                json.dumps({"name": "n" * 65, "description": "desc", "admin": admin_id})
            )

        # Description > 128
        with self.assertRaises(ValueError):
            self.team_service.create_team(
                json.dumps({"name": "DeltaTeam", "description": "d" * 129, "admin": admin_id})
            )

    def test_add_and_remove_users_from_team(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "tadmin", "display_name": "Team Admin"}))
        )["id"]
        u1_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "member1", "display_name": "Member One"}))
        )["id"]
        u2_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "member2", "display_name": "Member Two"}))
        )["id"]

        team_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "Avengers", "description": "Earths mightiest", "admin": admin_id})
            )
        )["id"]

        # Add users
        self.team_service.add_users_to_team(json.dumps({"id": team_id, "users": [u1_id, u2_id]}))
        users = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(users), 3)

        # Check get_user_teams from user service
        u1_teams = json.loads(self.user_service.get_user_teams(json.dumps({"id": u1_id})))
        self.assertEqual(len(u1_teams), 1)
        self.assertEqual(u1_teams[0]["name"], "Avengers")

        # Remove member 1
        self.team_service.remove_users_from_team(json.dumps({"id": team_id, "users": [u1_id]}))
        users_after = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(users_after), 2)
        remaining_ids = [u["id"] for u in users_after]
        self.assertNotIn(u1_id, remaining_ids)
        self.assertIn(u2_id, remaining_ids)

    def test_team_max_50_users_constraint(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "bigadmin", "display_name": "Big Admin"}))
        )["id"]
        team_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "BigTeam", "description": "Large", "admin": admin_id})
            )
        )["id"]

        # Create 50 users
        user_ids = []
        for i in range(50):
            uid = json.loads(
                self.user_service.create_user(json.dumps({"name": f"usr{i}", "display_name": f"User {i}"}))
            )["id"]
            user_ids.append(uid)

        # Adding 50 users when admin is already 1 would make 51 -> should fail total cap constraint
        with self.assertRaises(ValueError):
            self.team_service.add_users_to_team(json.dumps({"id": team_id, "users": user_ids}))

        # Adding 49 users (plus admin = 50) -> should succeed
        self.team_service.add_users_to_team(json.dumps({"id": team_id, "users": user_ids[:49]}))
        users = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(users), 50)

    # ------------------ PROJECT BOARD TESTS ------------------

    def test_create_and_list_board(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "badmin", "display_name": "Board Admin"}))
        )["id"]
        team_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "DevTeam", "description": "Dev", "admin": admin_id})
            )
        )["id"]

        board_id = json.loads(
            self.board_service.create_board(
                json.dumps(
                    {
                        "name": "Sprint 1",
                        "description": "First Sprint",
                        "team_id": team_id,
                        "creation_time": "2026-10-23 10:00:00",
                    }
                )
            )
        )["id"]

        boards = json.loads(self.board_service.list_boards(json.dumps({"id": team_id})))
        self.assertEqual(len(boards), 1)
        self.assertEqual(boards[0]["id"], board_id)
        self.assertEqual(boards[0]["name"], "Sprint 1")

    def test_board_name_unique_per_team(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "admin_uniq", "display_name": "Admin"}))
        )["id"]
        team1_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "TeamOne", "description": "T1", "admin": admin_id})
            )
        )["id"]
        team2_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "TeamTwo", "description": "T2", "admin": admin_id})
            )
        )["id"]

        # Create Sprint 1 in Team 1
        self.board_service.create_board(
            json.dumps({"name": "Sprint 1", "description": "T1 Sprint", "team_id": team1_id})
        )

        # Duplicate Sprint 1 in Team 1 -> Fails
        with self.assertRaises(ValueError):
            self.board_service.create_board(
                json.dumps({"name": "Sprint 1", "description": "T1 Duplicate", "team_id": team1_id})
            )

        # Sprint 1 in Team 2 -> Allowed!
        b2_res = self.board_service.create_board(
            json.dumps({"name": "Sprint 1", "description": "T2 Sprint", "team_id": team2_id})
        )
        self.assertIn("id", json.loads(b2_res))

    def test_add_task_and_update_status(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "devlead", "display_name": "Lead"}))
        )["id"]
        team_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "CoreTeam", "description": "Core", "admin": admin_id})
            )
        )["id"]
        board_id = json.loads(
            self.board_service.create_board(
                json.dumps({"name": "Sprint Alpha", "description": "Alpha", "team_id": team_id})
            )
        )["id"]

        task_id = json.loads(
            self.board_service.add_task(
                json.dumps(
                    {
                        "title": "Build Login API",
                        "description": "JWT Auth API",
                        "user_id": admin_id,
                        "board_id": board_id,
                    }
                )
            )
        )["id"]

        # Duplicate task title on same board should fail
        with self.assertRaises(ValueError):
            self.board_service.add_task(
                json.dumps(
                    {
                        "title": "Build Login API",
                        "description": "Another login",
                        "user_id": admin_id,
                        "board_id": board_id,
                    }
                )
            )

        # Update task status to IN_PROGRESS then COMPLETE
        self.board_service.update_task_status(json.dumps({"id": task_id, "status": "IN_PROGRESS"}))
        self.board_service.update_task_status(json.dumps({"id": task_id, "status": "COMPLETE"}))

        # Invalid status should fail
        with self.assertRaises(ValueError):
            self.board_service.update_task_status(json.dumps({"id": task_id, "status": "INVALID_STATUS"}))

    def test_close_board_constraints(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "qa_lead", "display_name": "QA"}))
        )["id"]
        team_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "QATeam", "description": "QA", "admin": admin_id})
            )
        )["id"]
        board_id = json.loads(
            self.board_service.create_board(
                json.dumps({"name": "Release Board", "description": "Rel", "team_id": team_id})
            )
        )["id"]

        task_id = json.loads(
            self.board_service.add_task(
                json.dumps(
                    {
                        "title": "Smoke Test",
                        "description": "Run smoke suite",
                        "user_id": admin_id,
                        "board_id": board_id,
                    }
                )
            )
        )["id"]

        # Trying to close while task is OPEN should fail
        with self.assertRaises(ValueError):
            self.board_service.close_board(json.dumps({"id": board_id}))

        # Mark task COMPLETE
        self.board_service.update_task_status(json.dumps({"id": task_id, "status": "COMPLETE"}))

        # Now closing board should succeed
        close_res = self.board_service.close_board(json.dumps({"id": board_id}))
        self.assertIn("success", close_res)

        # Trying to close again should fail
        with self.assertRaises(ValueError):
            self.board_service.close_board(json.dumps({"id": board_id}))

        # Adding task to CLOSED board should fail
        with self.assertRaises(ValueError):
            self.board_service.add_task(
                json.dumps(
                    {
                        "title": "New Task",
                        "description": "Desc",
                        "user_id": admin_id,
                        "board_id": board_id,
                    }
                )
            )

        # Closed board should no longer appear in list_boards
        open_boards = json.loads(self.board_service.list_boards(json.dumps({"id": team_id})))
        self.assertEqual(len(open_boards), 0)

    def test_export_board(self):
        admin_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "scrum_master", "display_name": "Scrum Master"}))
        )["id"]
        dev_id = json.loads(
            self.user_service.create_user(json.dumps({"name": "frontend_dev", "display_name": "Dev Guy"}))
        )["id"]
        team_id = json.loads(
            self.team_service.create_team(
                json.dumps({"name": "WebTeam", "description": "Web Platform", "admin": admin_id})
            )
        )["id"]
        board_id = json.loads(
            self.board_service.create_board(
                json.dumps({"name": "Sprint 42", "description": "Life, Universe", "team_id": team_id})
            )
        )["id"]

        t1 = json.loads(
            self.board_service.add_task(
                json.dumps(
                    {
                        "title": "Design UI",
                        "description": "Figma mockup",
                        "user_id": dev_id,
                        "board_id": board_id,
                    }
                )
            )
        )["id"]
        t2 = json.loads(
            self.board_service.add_task(
                json.dumps(
                    {
                        "title": "Develop UI",
                        "description": "React components",
                        "user_id": dev_id,
                        "board_id": board_id,
                    }
                )
            )
        )["id"]

        self.board_service.update_task_status(json.dumps({"id": t1, "status": "COMPLETE"}))
        self.board_service.update_task_status(json.dumps({"id": t2, "status": "IN_PROGRESS"}))

        export_res = json.loads(self.board_service.export_board(json.dumps({"id": board_id})))
        self.assertIn("out_file", export_res)
        filename = export_res["out_file"]
        filepath = os.path.join(self.out_dir, filename)

        self.assertTrue(os.path.exists(filepath))
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("PROJECT BOARD EXPORT", content)
        self.assertIn("Sprint 42", content)
        self.assertIn("WebTeam", content)
        self.assertIn("Design UI", content)
        self.assertIn("Develop UI", content)
        self.assertIn("COMPLETE", content)
        self.assertIn("IN PROGRESS", content)


if __name__ == "__main__":
    unittest.main()
