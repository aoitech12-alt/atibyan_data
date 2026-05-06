from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Assignment, Submission, Announcement, Document, ChatGroup, ChatMessage
from .serializers import (
    AssignmentSerializer,
    SubmissionSerializer,
    AnnouncementSerializer,
    DocumentSerializer,
    ChatGroupSerializer,
    ChatMessageSerializer,
)
from django.contrib.auth.models import User
from authentication.serializers import UserSerializer
from django.core.mail import send_mail
from django.conf import settings


# ──────────────────────────────────────────────────────────────────────────────
# Permission helpers
# ──────────────────────────────────────────────────────────────────────────────

class IsInstructor(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        try:
            return request.user.profile.role == 'instructor'
        except Exception:
            return False


class IsAdminUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_superuser


class IsInstructorOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        
        if user.is_superuser:
            return True
            
        # Check role from profile, case-insensitive
        try:
            role = user.profile.role.lower()
            return role == 'instructor' or role == 'admin'
        except Exception:
            return False


# ──────────────────────────────────────────────────────────────────────────────
# Assignment: instructors create, email sent to all students on creation
# ──────────────────────────────────────────────────────────────────────────────

class AssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssignmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    permission_classes = [IsInstructorOrAdmin]

    def get_queryset(self):
        user = self.request.user
        qs = Assignment.objects.all().order_by('-created_at')
        if not user.is_authenticated:
            return qs.none()
        if user.is_superuser:
            return qs
        try:
            role = user.profile.role.lower()
        except Exception:
            role = 'student'
            
        if role == 'instructor':
            qs = qs.filter(author=user)
        else:
            # Student sees broadcast (assigned_to is empty) or assigned to them
            from django.db.models import Q
            qs = qs.filter(Q(assigned_to__isnull=True) | Q(assigned_to=user))

        status_param = self.request.query_params.get('status')
        if status_param == 'submitted':
            qs = qs.filter(submissions__user=user)
        elif status_param == 'graded':
            qs = qs.filter(submissions__user=user, submissions__grade__isnull=False)
        elif status_param == 'pending' and role == 'student':
            # Exclude assignments already submitted by this student
            qs = qs.exclude(submissions__user=user)
        
        return qs.distinct()

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsInstructorOrAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        assignment = serializer.save(author=self.request.user)
        
        # Handle assigned_to if sent as comma-separated string or list
        assigned_to_data = self.request.data.get('assigned_to')
        if assigned_to_data:
            if isinstance(assigned_to_data, str):
                import json
                try:
                    # try to parse as json array or split by comma
                    if assigned_to_data.startswith('['):
                        ids = json.loads(assigned_to_data)
                    else:
                        ids = [int(i.strip()) for i in assigned_to_data.split(',') if i.strip().isdigit()]
                    assignment.assigned_to.set(ids)
                except Exception:
                    pass
            elif isinstance(assigned_to_data, list):
                assignment.assigned_to.set(assigned_to_data)
                
        self._notify_students(assignment)

    def _notify_students(self, assignment):
        """Send email notification to specific students or all students."""
        try:
            if assignment.assigned_to.exists():
                student_emails = list(assignment.assigned_to.exclude(email='').values_list('email', flat=True))
            else:
                student_emails = list(
                    User.objects.filter(profile__role='student', email__isnull=False)
                    .exclude(email='')
                    .values_list('email', flat=True)
                )
            
            if not student_emails:
                return

            due = assignment.due_date.strftime('%B %d, %Y at %H:%M')
            subject = f"New Assignment: {assignment.title}"
            message = (
                f"Hello,\n\n"
                f"A new assignment has been posted by {assignment.author.get_full_name() or assignment.author.username}.\n\n"
                f"Title:       {assignment.title}\n"
                f"Description: {assignment.description}\n"
                f"Due Date:    {due}\n\n"
                f"Please log in to the platform to view details and submit your work.\n\n"
                f"— Your Learning Platform"
            )
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=student_emails,
                fail_silently=True,
            )
        except Exception:
            pass  # Never let email failure break the request


# ──────────────────────────────────────────────────────────────────────────────
# Submission
# ──────────────────────────────────────────────────────────────────────────────

class SubmissionViewSet(viewsets.ModelViewSet):
    serializer_class = SubmissionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        assignment_id = self.request.query_params.get('assignment_id')

        if user.is_superuser:
            qs = Submission.objects.all()
        elif hasattr(user, 'profile') and user.profile.role == 'instructor':
            qs = Submission.objects.filter(assignment__author=user)
        else:
            qs = Submission.objects.filter(user=user)

        if assignment_id:
            qs = qs.filter(assignment_id=assignment_id)
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'], url_path='grade')
    def grade(self, request, pk=None):
        submission = self.get_object()
        # Only instructor who created the assignment or admin can grade
        user = request.user
        if not (user.is_superuser or (hasattr(user, 'profile') and user.profile.role == 'instructor' and submission.assignment.author == user)):
            return Response({'detail': 'Not authorized to grade this submission'}, status=403)
        
        grade_val = request.data.get('grade')
        feedback = request.data.get('feedback', '')
        
        if grade_val is None:
            return Response({'detail': 'Grade is required'}, status=400)
            
        submission.grade = grade_val
        submission.feedback = feedback
        submission.save()
        
        return Response(SubmissionSerializer(submission).data)


# ──────────────────────────────────────────────────────────────────────────────
# Announcement: ADMIN only can create/edit/delete. All authenticated can read.
# ──────────────────────────────────────────────────────────────────────────────

class AnnouncementViewSet(viewsets.ModelViewSet):
    queryset = Announcement.objects.all().order_by('-created_at')
    serializer_class = AnnouncementSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [permissions.IsAuthenticated()]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


# ──────────────────────────────────────────────────────────────────────────────
# Document: instructors & admin upload; all authenticated can read
# ──────────────────────────────────────────────────────────────────────────────

class DocumentViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.all().order_by('-uploaded_at')
    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsInstructorOrAdmin()]
        return [permissions.IsAuthenticated()]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)


# ──────────────────────────────────────────────────────────────────────────────
# User list: admin & instructors can view students; students cannot see list
# ──────────────────────────────────────────────────────────────────────────────

class UserListViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action in ['destroy', 'update', 'partial_update']:
            return [IsAdminUser()]
        return [IsInstructorOrAdmin()]

    def get_queryset(self):
        role = self.request.query_params.get('role')
        qs = User.objects.select_related('profile').all()
        if role:
            qs = qs.filter(profile__role=role)
        return qs


# ──────────────────────────────────────────────────────────────────────────────
# Admin-only dashboard stats endpoint
# ──────────────────────────────────────────────────────────────────────────────

class AdminDashboardViewSet(viewsets.ViewSet):
    permission_classes = [IsAdminUser]

    @action(detail=False, methods=['get'], url_path='stats')
    def stats(self, request):
        from authentication.models import Profile
        total_students = Profile.objects.filter(role='student').count()
        total_instructors = Profile.objects.filter(role='instructor').count()
        total_assignments = Assignment.objects.count()
        total_submissions = Submission.objects.count()
        total_announcements = Announcement.objects.count()
        total_documents = Document.objects.count()

        recent_students = UserSerializer(
            User.objects.filter(profile__role='student').order_by('-date_joined')[:10],
            many=True,
            context={'request': request},
        ).data

        return Response({
            'total_students': total_students,
            'total_instructors': total_instructors,
            'total_assignments': total_assignments,
            'total_submissions': total_submissions,
            'total_announcements': total_announcements,
            'total_documents': total_documents,
            'recent_students': recent_students,
        })


# ──────────────────────────────────────────────────────────────────────────────
# Chat ViewSets
# ──────────────────────────────────────────────────────────────────────────────

class ChatUserViewSet(viewsets.ReadOnlyModelViewSet):
    """List users available for chat."""
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return User.objects.exclude(id=self.request.user.id).select_related('profile')


class ChatGroupViewSet(viewsets.ModelViewSet):
    serializer_class = ChatGroupSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return ChatGroup.objects.filter(
            models.Q(members=user) | models.Q(creator=user)
        ).distinct().order_by('-created_at')

    def perform_create(self, serializer):
        group = serializer.save(creator=self.request.user)
        group.members.add(self.request.user)
        
        # Handle members from request data
        member_ids = self.request.data.get('members', [])
        if member_ids:
            group.members.add(*member_ids)

    @action(detail=True, methods=['post'], url_path='add-member')
    def add_member(self, request, pk=None):
        group = self.get_object()
        user_id = request.data.get('user_id')
        if user_id:
            group.members.add(user_id)
        return Response(ChatGroupSerializer(group, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='remove-member')
    def remove_member(self, request, pk=None):
        group = self.get_object()
        user_id = request.data.get('user_id')
        if user_id:
            group.members.remove(user_id)
        return Response(ChatGroupSerializer(group, context={'request': request}).data)


class ChatMessageViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ChatMessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        user_id = self.request.query_params.get('user_id')
        group_id = self.request.query_params.get('group_id')

        qs = ChatMessage.objects.all().order_by('timestamp')

        if group_id:
            return qs.filter(group_id=group_id)
        if user_id:
            # P2P messages between current user and user_id
            return qs.filter(
                (models.Q(sender=user) & models.Q(receiver_id=user_id)) |
                (models.Q(sender_id=user_id) & models.Q(receiver=user))
            )
        
        return qs.none()

