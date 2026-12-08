from django.urls import path

from .views import CustomerDetailView, CustomerListView, CustomerStatusView, MyDetailsView

urlpatterns = [
    path("me/", MyDetailsView.as_view()),
    path("", CustomerListView.as_view()),
    path("<uuid:pk>/", CustomerDetailView.as_view()),
    path("<uuid:pk>/status/", CustomerStatusView.as_view()),
]