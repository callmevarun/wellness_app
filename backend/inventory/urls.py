from django.urls import path

from .views import (
    CustomerProductsView, MySharingView, MyStockView, ProductDetailView,
    ProductListCreateView, ProductStatusView, PurchaseView, StaffSharingView, AdjustPackageView,
)

urlpatterns = [
    path("products/", ProductListCreateView.as_view()),
    path("products/<uuid:pk>/", ProductDetailView.as_view()),
    path("customers/<uuid:customer_id>/products/", CustomerProductsView.as_view()),
    path("customer-products/<uuid:customer_product_id>/purchases/", PurchaseView.as_view()),
    path("customer-products/<uuid:pk>/", StaffSharingView.as_view()),
    path("my/products/<uuid:pk>/sharing/", MySharingView.as_view()),
    path("my/stock/", MyStockView.as_view()),
    path("packages/<uuid:pk>/adjust/", AdjustPackageView.as_view()),
    path("customer-products/<uuid:pk>/status/", ProductStatusView.as_view()),
]