from django.urls import path

from .views import (
    CsrfView, GoogleLoginView, LoginView, LogoutView, MeView, MfaVerifyView, PasswordResetConfirmView, PasswordResetRequestView,
    RegisterView, ResendVerificationView, VerifyEmailView,
)

urlpatterns = [
    path("register/", RegisterView.as_view()),
    path("verify-email/", VerifyEmailView.as_view()),
    path("resend-verification/", ResendVerificationView.as_view()),
    path("csrf/", CsrfView.as_view()),
    path("login/", LoginView.as_view()),
    path("google/", GoogleLoginView.as_view()),
    path("logout/", LogoutView.as_view()),
    path("mfa/verify/", MfaVerifyView.as_view()),
    path("password-reset/", PasswordResetRequestView.as_view()),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view()),
    path("me/", MeView.as_view()),
]