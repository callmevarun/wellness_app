from django.urls import path

from .views import ScheduleDetailView, ScheduleEndView, ScheduleListCreateView

urlpatterns = [
    path("customer-products/<uuid:customer_product_id>/schedules/", ScheduleListCreateView.as_view()),
    path("schedules/<uuid:pk>/", ScheduleDetailView.as_view()),
    path("schedules/<uuid:pk>/end/", ScheduleEndView.as_view()),
]