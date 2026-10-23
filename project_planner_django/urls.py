from django.urls import include, path

urlpatterns = [
    path("api/", include("planner_app.urls")),
    path("", include("planner_app.urls")),
]
