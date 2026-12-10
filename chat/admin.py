from django.contrib import admin
from .models import Message


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['sender', 'receiver', 'short_content', 'created', 'is_read']
    list_filter = ['is_read', 'created']
    search_fields = ['content', 'sender__username', 'receiver__username']

    @admin.display(description='متن پیام')
    def short_content(self, obj):
        return obj.content[:40]
