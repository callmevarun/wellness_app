from django.contrib import admin
from django.urls import include, path
from django_otp.admin import OTPAdminSite

admin.site.__class__ = OTPAdminSite

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/customers/", include("customers.urls")),
    path("api/inventory/", include("inventory.urls")),
    path("api/tracking/", include("tracking.urls")),
    path("api/notifications/", include("notifications.urls")),
]