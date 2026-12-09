from django.urls import path

from .views import ProductDetailView, ProductListCreateView

urlpatterns = [
    path("products/", ProductListCreateView.as_view()),
    path("products/<uuid:pk>/", ProductDetailView.as_view()),
]