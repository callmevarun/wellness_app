from django.urls import path

from .views_meals import MealCorrectView, MealScheduleEndView, MealScheduleListCreateView, MyMealsView
from .views import (
    CustomerDoseHistoryView, CustomerWeightsView, GoalListCreateView, GoalStatusView, MyDosesView,
    CustomerProfileView, MyWeightsView, ScheduleDetailView, ScheduleEndView, ScheduleListCreateView, StaffDoseCorrectView,
    WeightCorrectView,
)

urlpatterns = [
    path("customer-products/<uuid:customer_product_id>/schedules/", ScheduleListCreateView.as_view()),
    path("schedules/<uuid:pk>/", ScheduleDetailView.as_view()),
    path("schedules/<uuid:pk>/end/", ScheduleEndView.as_view()),
    path("my/doses/", MyDosesView.as_view()),
    path("my/meals/", MyMealsView.as_view()),
    path("meals/correct/", MealCorrectView.as_view()),
    path("customers/<uuid:customer_id>/meal-schedules/", MealScheduleListCreateView.as_view()),
    path("meal-schedules/<uuid:pk>/end/", MealScheduleEndView.as_view()),
    path("doses/correct/", StaffDoseCorrectView.as_view()),
    path("customers/<uuid:customer_id>/doses/", CustomerDoseHistoryView.as_view()),
    path("customers/<uuid:customer_id>/weights/", CustomerWeightsView.as_view()),
    path("weights/<uuid:pk>/correct/", WeightCorrectView.as_view()),
    path("customers/<uuid:customer_id>/goals/", GoalListCreateView.as_view()),
    path("goals/<uuid:pk>/status/", GoalStatusView.as_view()),
    path("my/weights/", MyWeightsView.as_view()),
    path("customers/<uuid:customer_id>/profile/", CustomerProfileView.as_view()),
]