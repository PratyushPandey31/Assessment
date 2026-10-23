from django.urls import path
from planner_app import views

urlpatterns = [
    # Users
    path("users/", views.users_view, name="users"),
    path("users/<str:user_id>/", views.user_detail_view, name="user_detail"),
    path("users/<str:user_id>/teams/", views.user_teams_view, name="user_teams"),

    # Teams
    path("teams/", views.teams_view, name="teams"),
    path("teams/<str:team_id>/", views.team_detail_view, name="team_detail"),
    path("teams/<str:team_id>/users/", views.team_users_view, name="team_users"),
    path("teams/<str:team_id>/boards/", views.team_boards_view, name="team_boards"),

    # Boards & Tasks
    path("boards/", views.boards_view, name="boards"),
    path("boards/<str:board_id>/close/", views.board_close_view, name="board_close"),
    path("boards/<str:board_id>/tasks/", views.board_tasks_view, name="board_tasks"),
    path("boards/<str:board_id>/export/", views.board_export_view, name="board_export"),
    path("tasks/<str:task_id>/", views.task_status_view, name="task_status"),
]
