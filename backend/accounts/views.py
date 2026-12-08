from django.contrib.auth import authenticate, login
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import services
from .access import get_access_state
from .serializers import EmailSerializer, LoginSerializer, RegisterSerializer, TokenSerializer

GENERIC_REGISTER = {"detail": "If this email can be registered, a verification email has been sent."}
GENERIC_RESEND = {"detail": "If this account needs verification, an email has been sent."}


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