from django.contrib.auth import authenticate, login
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .access import get_access_state
from .serializers import LoginSerializer


class LoginView(APIView):
    permission_classes = [AllowAny]  # anonymous users must be able to log in

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        if user is None:  # same message for wrong email and wrong password
            return Response({"detail": "Invalid email or password."}, status=401)
        login(request, user)  # creates the session, even for pending users
        return Response({"access_state": get_access_state(user).value})


class MeView(APIView):
    permission_classes = [IsAuthenticated]  # NOT the default, so pending users can see their state

    def get(self, request):
        user = request.user
        return Response({
            "email": user.email,
            "role": user.role,
            "access_state": get_access_state(user).value,
        })