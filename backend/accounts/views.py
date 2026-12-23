from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from . import google_signin, mfa, services
from .access import get_access_state
from .serializers import (
    CodeSerializer, EmailSerializer, GoogleCredentialSerializer, LoginSerializer, PasswordResetConfirmSerializer, RegisterSerializer, TokenSerializer,
)
GENERIC_REGISTER = {"detail": "If this email can be registered, a verification email has been sent."}
GENERIC_RESEND = {"detail": "If this account needs verification, an email has been sent."}


@method_decorator(csrf_protect, name="dispatch")          # DRF skips CSRF for anonymous users; force it
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]      # NEW: limits repeated attempts
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response({"detail": "Invalid email or password."}, status=401)
        login(request, user)
        return Response({"access_state": get_access_state(user).value})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response({
            "email": user.email,
            "role": user.role,
            "access_state": get_access_state(user).value,
        })


class RegisterView(APIView):
    permission_classes = [AllowAny]              # anonymous visitors must be able to register
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)   # only email and password are read; a "role" is ignored
        serializer.is_valid(raise_exception=True)
        services.register_customer(
            serializer.validated_data["email"],
            serializer.validated_data["password"],
        )
        return Response(GENERIC_REGISTER, status=202)        # same answer whether or not the email existed


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "email_verification"

    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.verify_email_token(serializer.validated_data["token"])
        except services.InvalidToken:
            return Response({"detail": "This link is invalid or has expired."}, status=400)
        return Response({"detail": "Email verified."})


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "email_verification"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.resend_verification(serializer.validated_data["email"])
        return Response(GENERIC_RESEND, status=202)
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]       # any logged-in user may log out, whatever their approval status

    def post(self, request):
        logout(request)                          # deletes the session on the server
        return Response({"detail": "Logged out."})
@method_decorator(ensure_csrf_cookie, name="dispatch")    # makes Django send the csrftoken cookie
class CsrfView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"detail": "CSRF cookie set."})
GENERIC_RESET = {"detail": "If an account exists for this email, a reset link has been sent."}
class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(serializer.validated_data["email"])
        return Response(GENERIC_RESET, status=202)                   # identical whether or not the account exists


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            services.confirm_password_reset(data["uid"], data["token"], data["password"])
        except services.InvalidResetLink:
            return Response({"detail": "This link is invalid or has expired."}, status=400)
        except services.PasswordRejected as exc:
            return Response({"password": exc.messages}, status=400)
        return Response({"detail": "Password changed. You can now log in."})
class MfaVerifyView(APIView):
    permission_classes = [IsAuthenticated]       # step two: the password step has already happened
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "mfa"

    def post(self, request):
        user = request.user
        if not mfa.requires_mfa(user):
            return Response({"detail": "This account does not use multi-factor login."}, status=403)
        if not mfa.has_totp_device(user):
            return Response(
                {"detail": "Multi-factor login is not set up for this account. Contact the administrator."},
                status=400,
            )
        serializer = CodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        device, kind = mfa.verify_code(request, serializer.validated_data["code"])
        if device is None:
            return Response({"detail": "That code is not valid."}, status=400)    # never says which part was wrong
        payload = {"access_state": get_access_state(request.user).value}
        if kind == "recovery":
            payload["recovery_code_used"] = True
            payload["recovery_codes_remaining"] = mfa.recovery_codes_remaining(user)
        return Response(payload)


@method_decorator(csrf_protect, name="dispatch")          # stops another site signing you into ITS account
class GoogleLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"                              # shares the password login's limit

    def post(self, request):
        serializer = GoogleCredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            claims = google_signin.verify_credential(serializer.validated_data["credential"])
            user = services.sign_in_with_google(claims)
        except google_signin.InvalidGoogleToken:
            return Response({"detail": "Google sign-in failed. Please try again."}, status=400)
        except google_signin.GoogleUnavailable:
            return Response({"detail": "Google sign-in is unavailable right now."}, status=503)
        except services.GoogleSignInRefused as exc:
            return Response({"detail": str(exc)}, status=403)
        login(request, user)                              # the same session cookie as a password login
        return Response({"access_state": get_access_state(user).value})