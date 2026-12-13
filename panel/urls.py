from django.contrib.auth.views import LogoutView
from django.urls import path
from django.views.generic import RedirectView

from . import participant, views
from .admin import accounts_admin


urlpatterns = [
    path("", RedirectView.as_view(pattern_name="dashboard")),
    path("admin/", accounts_admin.urls),
    path("panel/logowanie/", views.OperatorLogin.as_view(), name="login"),
    path("panel/wyloguj/", LogoutView.as_view(), name="logout"),
    path("panel/", views.dashboard, name="dashboard"),
    path("panel/sprawy/<int:pk>/", views.inspection_detail, name="inspection_detail"),
    path("panel/sprawy/<int:pk>/zdjecia/<int:slot>/", views.inspection_photo, name="inspection_photo"),
    path("panel/sprawy/<int:pk>/usun/", views.inspection_delete, name="inspection_delete"),
    path("inspekcja/", participant.page, name="participant_inspection"),
    path("api/inspekcja/", participant.data, name="participant_inspection_data"),
    path("api/inspekcja/regulamin/", participant.accept, name="participant_accept"),
    path("api/inspekcja/zdjecia/<int:slot>/", participant.photo, name="participant_photo"),
    path("api/inspekcja/zakoncz/", participant.finish, name="participant_finish"),
]
