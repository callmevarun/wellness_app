from django.urls import path

from .views import (
    CustomerDoseHistoryView, MyDosesView, ScheduleDetailView, ScheduleEndView,
    ScheduleListCreateView, StaffDoseCorrectView,
)

urlpatterns = [
    path("customer-products/<uuid:customer_product_id>/schedules/", ScheduleListCreateView.as_view()),
    path("schedules/<uuid:pk>/", ScheduleDetailView.as_view()),
    path("schedules/<uuid:pk>/end/", ScheduleEndView.as_view()),
    path("my/doses/", MyDosesView.as_view()),
    path("doses/correct/", StaffDoseCorrectView.as_view()),
    path("customers/<uuid:customer_id>/doses/", CustomerDoseHistoryView.as_view()),
]