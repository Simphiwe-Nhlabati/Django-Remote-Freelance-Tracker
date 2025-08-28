from django.contrib.auth import authenticate, get_user_model
from django_otp import devices_for_user
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=12)

    class Meta:
        model = User
        fields = ["username", "email", "password", "first_name", "last_name", "role"]

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class MFAAwareTokenObtainPairSerializer(TokenObtainPairSerializer):
    otp_token = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        username = attrs.get(self.username_field)
        password = attrs.get("password")
        otp_token = attrs.get("otp_token")

        user = authenticate(username=username, password=password)
        if not user:
            raise serializers.ValidationError("Invalid credentials")

        # If user has OTP device(s), require token
        has_device = any(getattr(dev, "confirmed", False) for dev in devices_for_user(user))
        if has_device:
            if not otp_token:
                raise serializers.ValidationError("MFA required")
            valid = False
            for dev in devices_for_user(user):
                if dev.verify_token(otp_token):
                    valid = True
                    break
            if not valid:
                raise serializers.ValidationError("Invalid OTP")

        data = super().validate({"username": username, "password": password})
        data["mfa"] = "required" if has_device else "not_enabled"
        return data


class TOTPSetupSerializer(serializers.Serializer):
    otp_uri = serializers.CharField(read_only=True)


class TOTPVerifySerializer(serializers.Serializer):
    otp_token = serializers.CharField()
