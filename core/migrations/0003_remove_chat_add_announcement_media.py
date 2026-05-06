from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_chatgroup_chatmessage_group'),
    ]

    operations = [
        # Drop chat tables
        migrations.DeleteModel(name='ChatMessage'),
        migrations.DeleteModel(name='ChatGroup'),

        # Add image + video to Announcement
        migrations.AddField(
            model_name='announcement',
            name='image',
            field=models.ImageField(blank=True, null=True, upload_to='announcements/images/'),
        ),
        migrations.AddField(
            model_name='announcement',
            name='video',
            field=models.FileField(blank=True, null=True, upload_to='announcements/videos/'),
        ),
    ]
