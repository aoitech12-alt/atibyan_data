from rest_framework import serializers
from django.contrib.auth.models import User
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

class UserSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    full_name = serializers.CharField(source='profile.full_name', read_only=True)
    image = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'role', 'full_name', 'image')

    def get_role(self, obj):
        if obj.is_superuser:
            return 'admin'
        try:
            return obj.profile.role
        except Exception:
            return 'student' # Default fallback

    def get_image(self, obj):
        try:
            if obj.profile.image:
                request = self.context.get('request')
                if request:
                    return request.build_absolute_uri(obj.profile.image.url)
                return obj.profile.image.url
        except Exception:
            pass
        return None

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    role = serializers.CharField(required=False, default='student')

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'password', 'role')

    def create(self, validated_data):
        role = validated_data.pop('role', 'student')
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        from .models import Profile
        # The signal create_profile already created a profile. We just update the role.
        profile, _ = Profile.objects.get_or_create(user=user)
        profile.role = role.lower()
        profile.save()
        user.refresh_from_db()
        return user

class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['email'] = user.email
        return token
