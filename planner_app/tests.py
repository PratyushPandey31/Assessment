import json
import os
import shutil
import tempfile
from django.test import Client, TestCase
from storage import default_storage


class DjangoAPITestCase(TestCase):
    def setUp(self):
        self.client = Client()
        # Clear storage for clean test slate
        default_storage.clear()

    def tearDown(self):
        default_storage.clear()

    def test_full_workflow_via_http(self):
        # 1. Create User
        u1_resp = self.client.post(
            "/api/users/",
            data=json.dumps({"name": "dj_alice", "display_name": "Alice Django"}),
            content_type="application/json",
        )
        self.assertEqual(u1_resp.status_code, 201)
        u1_id = u1_resp.json()["id"]

        u2_resp = self.client.post(
            "/api/users/",
            data=json.dumps({"name": "dj_bob", "display_name": "Bob Django"}),
            content_type="application/json",
        )
        self.assertEqual(u2_resp.status_code, 201)
        u2_id = u2_resp.json()["id"]

        # 2. List Users
        list_resp = self.client.get("/api/users/")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.json()), 2)

        # 3. Describe User
        desc_resp = self.client.get(f"/api/users/{u1_id}/")
        self.assertEqual(desc_resp.status_code, 200)
        self.assertEqual(desc_resp.json()["name"], "dj_alice")

        # 4. Create Team
        t_resp = self.client.post(
            "/api/teams/",
            data=json.dumps({"name": "RocketTeam", "description": "Space team", "admin": u1_id}),
            content_type="application/json",
        )
        self.assertEqual(t_resp.status_code, 201)
        team_id = t_resp.json()["id"]

        # 5. Add user to team
        add_resp = self.client.post(
            f"/api/teams/{team_id}/users/",
            data=json.dumps({"users": [u2_id]}),
            content_type="application/json",
        )
        self.assertEqual(add_resp.status_code, 200)

        # 6. List team users
        tusers_resp = self.client.get(f"/api/teams/{team_id}/users/")
        self.assertEqual(tusers_resp.status_code, 200)
        self.assertEqual(len(tusers_resp.json()), 2)

        # 7. Create Board
        b_resp = self.client.post(
            "/api/boards/",
            data=json.dumps({"name": "Sprint Mars", "description": "Mars Mission", "team_id": team_id}),
            content_type="application/json",
        )
        self.assertEqual(b_resp.status_code, 201)
        board_id = b_resp.json()["id"]

        # 8. Add Task
        task_resp = self.client.post(
            f"/api/boards/{board_id}/tasks/",
            data=json.dumps({"title": "Design Rocket", "description": "CAD design", "user_id": u2_id}),
            content_type="application/json",
        )
        self.assertEqual(task_resp.status_code, 201)
        task_id = task_resp.json()["id"]

        # 9. Try closing board while task is OPEN -> should fail with 400
        close_fail_resp = self.client.post(f"/api/boards/{board_id}/close/")
        self.assertEqual(close_fail_resp.status_code, 400)

        # 10. Update task to COMPLETE
        upd_task_resp = self.client.patch(
            f"/api/tasks/{task_id}/",
            data=json.dumps({"status": "COMPLETE"}),
            content_type="application/json",
        )
        self.assertEqual(upd_task_resp.status_code, 200)

        # 11. Now close board -> should succeed with 200
        close_ok_resp = self.client.post(f"/api/boards/{board_id}/close/")
        self.assertEqual(close_ok_resp.status_code, 200)

        # 12. Export board
        export_resp = self.client.get(f"/api/boards/{board_id}/export/")
        self.assertEqual(export_resp.status_code, 200)
        self.assertIn("out_file", export_resp.json())
