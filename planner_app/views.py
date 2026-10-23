import json
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from project_board import ProjectBoard
from team import Team
from user import User

# Service instances using default storage
user_service = User()
team_service = Team()
board_service = ProjectBoard()


def _get_request_json(request) -> dict:
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        raise ValueError("Malformed JSON request body.")


# ---------------- USER VIEWS ----------------


@csrf_exempt
def users_view(request):
    if request.method == "POST":
        try:
            body = request.body.decode("utf-8")
            res_str = user_service.create_user(body)
            return JsonResponse(json.loads(res_str), status=201)
        except (ValueError, TypeError) as e:
            return JsonResponse({"error": str(e)}, status=400)
    elif request.method == "GET":
        try:
            res_str = user_service.list_users()
            return JsonResponse(json.loads(res_str), safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
    return HttpResponse(status=405)


@csrf_exempt
def user_detail_view(request, user_id):
    if request.method == "GET":
        try:
            res_str = user_service.describe_user(json.dumps({"id": user_id}))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=404 if "does not exist" in str(e) else 400)
    elif request.method in ["PUT", "PATCH"]:
        try:
            data = _get_request_json(request)
            payload = {"id": user_id, "user": data.get("user", data)}
            res_str = user_service.update_user(json.dumps(payload))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)


@csrf_exempt
def user_teams_view(request, user_id):
    if request.method == "GET":
        try:
            res_str = user_service.get_user_teams(json.dumps({"id": user_id}))
            return JsonResponse(json.loads(res_str), safe=False, status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=404 if "does not exist" in str(e) else 400)
    return HttpResponse(status=405)


# ---------------- TEAM VIEWS ----------------


@csrf_exempt
def teams_view(request):
    if request.method == "POST":
        try:
            body = request.body.decode("utf-8")
            res_str = team_service.create_team(body)
            return JsonResponse(json.loads(res_str), status=201)
        except (ValueError, TypeError) as e:
            return JsonResponse({"error": str(e)}, status=400)
    elif request.method == "GET":
        try:
            res_str = team_service.list_teams()
            return JsonResponse(json.loads(res_str), safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
    return HttpResponse(status=405)


@csrf_exempt
def team_detail_view(request, team_id):
    if request.method == "GET":
        try:
            res_str = team_service.describe_team(json.dumps({"id": team_id}))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=404 if "does not exist" in str(e) else 400)
    elif request.method in ["PUT", "PATCH"]:
        try:
            data = _get_request_json(request)
            payload = {"id": team_id, "team": data.get("team", data)}
            res_str = team_service.update_team(json.dumps(payload))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)


@csrf_exempt
def team_users_view(request, team_id):
    if request.method == "GET":
        try:
            res_str = team_service.list_team_users(json.dumps({"id": team_id}))
            return JsonResponse(json.loads(res_str), safe=False, status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=404 if "does not exist" in str(e) else 400)
    elif request.method == "POST":
        try:
            data = _get_request_json(request)
            payload = {"id": team_id, "users": data.get("users", [])}
            res_str = team_service.add_users_to_team(json.dumps(payload))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
    elif request.method == "DELETE":
        try:
            data = _get_request_json(request)
            payload = {"id": team_id, "users": data.get("users", [])}
            res_str = team_service.remove_users_from_team(json.dumps(payload))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)


@csrf_exempt
def team_boards_view(request, team_id):
    if request.method == "GET":
        try:
            res_str = board_service.list_boards(json.dumps({"id": team_id}))
            return JsonResponse(json.loads(res_str), safe=False, status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=404 if "does not exist" in str(e) else 400)
    return HttpResponse(status=405)


# ---------------- BOARD & TASK VIEWS ----------------


@csrf_exempt
def boards_view(request):
    if request.method == "POST":
        try:
            body = request.body.decode("utf-8")
            res_str = board_service.create_board(body)
            return JsonResponse(json.loads(res_str), status=201)
        except (ValueError, TypeError) as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)


@csrf_exempt
def board_close_view(request, board_id):
    if request.method == "POST":
        try:
            res_str = board_service.close_board(json.dumps({"id": board_id}))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)


@csrf_exempt
def board_tasks_view(request, board_id):
    if request.method == "POST":
        try:
            data = _get_request_json(request)
            data["board_id"] = board_id
            res_str = board_service.add_task(json.dumps(data))
            return JsonResponse(json.loads(res_str), status=201)
        except (ValueError, TypeError) as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)


@csrf_exempt
def task_status_view(request, task_id):
    if request.method in ["PUT", "PATCH", "POST"]:
        try:
            data = _get_request_json(request)
            data["id"] = task_id
            res_str = board_service.update_task_status(json.dumps(data))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)


@csrf_exempt
def board_export_view(request, board_id):
    if request.method in ["GET", "POST"]:
        try:
            res_str = board_service.export_board(json.dumps({"id": board_id}))
            return JsonResponse(json.loads(res_str), status=200)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
    return HttpResponse(status=405)
