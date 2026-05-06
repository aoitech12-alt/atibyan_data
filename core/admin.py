from django.contrib import admin
from .models import Assignment, Submission, Announcement, Document

@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'due_date', 'created_at')
    search_fields = ('title', 'description')
    list_filter = ('author', 'due_date')

@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ('assignment', 'user', 'submitted_at', 'grade')
    list_filter = ('assignment', 'grade')

@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'created_at')

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'uploaded_by', 'file_type', 'uploaded_at')
