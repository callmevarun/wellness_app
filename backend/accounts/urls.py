from django.urls import path

from .views import LoginView, MeView, RegisterView, ResendVerificationView, VerifyEmailView

urlpatterns = [
    path("register/", RegisterView.as_view()),
    path("verify-email/", VerifyEmailView.as_view()),
    path("resend-verification/", ResendVerificationView.as_view()),
    path("login/", LoginView.as_view()),
    path("me/", MeView.as_view()),
]