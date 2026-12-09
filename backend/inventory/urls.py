from django.urls import path

from .views import CustomerProductsView, ProductDetailView, ProductListCreateView, PurchaseView

urlpatterns = [
    path("products/", ProductListCreateView.as_view()),
    path("products/<uuid:pk>/", ProductDetailView.as_view()),
    path("customers/<uuid:customer_id>/products/", CustomerProductsView.as_view()),
    path("customer-products/<uuid:customer_product_id>/purchases/", PurchaseView.as_view()),
]