from rest_framework import serializers
from .models import Assignment, Submission, Announcement, Document, ChatGroup, ChatMessage
from django.contrib.auth.models import User


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username')


class AssignmentSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    author_name = serializers.ReadOnlyField(source='author.username')
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Assignment
        fields = ('id', 'title', 'description', 'due_date', 'file', 'file_url', 'created_at', 'author', 'author_name', 'assigned_to')
        extra_kwargs = {'file': {'write_only': True}}

    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None


class SubmissionSerializer(serializers.ModelSerializer):
    user = AuthorSerializer(read_only=True)
    user_name = serializers.SerializerMethodField()
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Submission
        fields = ('id', 'assignment', 'user', 'user_name', 'file', 'file_url', 'submitted_at', 'grade', 'feedback')
        extra_kwargs = {'file': {'write_only': True}}

    def get_user_name(self, obj):
        try:
            return obj.user.profile.full_name or obj.user.username
        except Exception:
            return obj.user.username

    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None


class AnnouncementSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    author_name = serializers.ReadOnlyField(source='author.username')
    image_url = serializers.SerializerMethodField()
    video_url = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = ('id', 'title', 'content', 'image', 'image_url', 'video', 'video_url',
                  'created_at', 'author', 'author_name')
        extra_kwargs = {
            'image': {'write_only': True, 'required': False},
            'video': {'write_only': True, 'required': False},
        }

    def get_image_url(self, obj):
        request = self.context.get('request')
        if obj.image and request:
            return request.build_absolute_uri(obj.image.url)
        return None

    def get_video_url(self, obj):
        request = self.context.get('request')
        if obj.video and request:
            return request.build_absolute_uri(obj.video.url)
        return None


class DocumentSerializer(serializers.ModelSerializer):
    uploaded_by = AuthorSerializer(read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = ('id', 'title', 'file', 'file_url', 'file_type', 'uploaded_at', 'uploaded_by')
        extra_kwargs = {'file': {'write_only': True}}

    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None


class ChatGroupSerializer(serializers.ModelSerializer):
    creator = AuthorSerializer(read_only=True)
    member_details = AuthorSerializer(source='members', many=True, read_only=True)

    class Meta:
        model = ChatGroup
        fields = '__all__'


class ChatMessageSerializer(serializers.ModelSerializer):
    sender = AuthorSerializer(read_only=True)

    class Meta:
        model = ChatMessage
        fields = '__all__'
