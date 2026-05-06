from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AssignmentViewSet, SubmissionViewSet, AnnouncementViewSet,
    DocumentViewSet, UserListViewSet, AdminDashboardViewSet,
    ChatUserViewSet, ChatGroupViewSet, ChatMessageViewSet
)

router = DefaultRouter()
router.register(r'assignments', AssignmentViewSet, basename='assignment')
router.register(r'submissions', SubmissionViewSet, basename='submission')
router.register(r'announcements', AnnouncementViewSet, basename='announcement')
router.register(r'documents', DocumentViewSet, basename='document')
router.register(r'users', UserListViewSet, basename='user')
router.register(r'admin-dashboard', AdminDashboardViewSet, basename='admin-dashboard')
router.register(r'chat-users', ChatUserViewSet, basename='chat-user')
router.register(r'chat-groups', ChatGroupViewSet, basename='chat-group')
router.register(r'chat', ChatMessageViewSet, basename='chat')

urlpatterns = [
    path('', include(router.urls)),
]
