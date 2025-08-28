from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model
import logging

# NEW imports
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit
from django_otp.plugins.otp_totp.models import TOTPDevice
from .serializers import MFAAwareTokenObtainPairSerializer
from .permissions import HasRole

logger = logging.getLogger(__name__)
User = get_user_model()


class CustomTokenObtainPairView(TokenObtainPairView):
    """
    MFA-aware token obtain:
    - If user has a confirmed TOTP device, requires otp_token in POST.
    """
    serializer_class = MFAAwareTokenObtainPairSerializer

    @method_decorator(ratelimit(key='ip', rate='5/m', block=True), name='dispatch')
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            username = request.data.get('username')
            logger.info(f"Successful login for user: {username}")
            try:
                user = User.objects.get(username=username)
                response.data.update({
                    'user_id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                })
            except User.DoesNotExist:
                pass
        else:
            logger.warning(f"Failed login for username: {request.data.get('username')}")
        return response


class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        logger.info("Token refresh attempt")
        return super().post(request, *args, **kwargs)


class LogoutView(APIView):
    def post(self, request):
        try:
            refresh_token = request.data["refresh"]
            token = RefreshToken(refresh_token)
            token.blacklist()
            logger.info("User logged out successfully. Token blacklisted.")
            return Response("Successfully logged out.", status=status.HTTP_205_RESET_CONTENT)
        except Exception as e:
            logger.error(f"Error during logout: {str(e)}")
            return Response("Invalid token.", status=status.HTTP_400_BAD_REQUEST)


class TokenVerifyView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        token = request.data.get('token')
        if not token:
            return Response("Token is required", status=status.HTTP_400_BAD_REQUEST)
        try:
            RefreshToken(token).verify()
            return Response({"valid": True}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.warning(f"Token verification failed: {str(e)}")
            return Response({"valid": False}, status=status.HTTP_401_UNAUTHORIZED)


class TOTPSetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        device, _created = TOTPDevice.objects.get_or_create(
            user=request.user, name="default", defaults={"confirmed": False}
        )
        if device.confirmed:
            return Response({"detail": "MFA already enabled"}, status=400)
        return Response({"otp_uri": device.config_url}, status=200)


class TOTPVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = request.data.get("otp_token")
        try:
            device = TOTPDevice.objects.get(user=request.user, name="default")
        except TOTPDevice.DoesNotExist:
            return Response({"detail": "MFA not initialized"}, status=400)
        if device.verify_token(token):
            device.confirmed = True
            device.save()
            return Response({"detail": "MFA enabled"}, status=200)
        return Response({"detail": "Invalid token"}, status=400)


class AdminOnlyExampleView(APIView):
    permission_classes = [IsAuthenticated, HasRole]
    required_role = "admin"

    def get(self, request):
        return Response({"detail": "You are an admin"}, status=200)