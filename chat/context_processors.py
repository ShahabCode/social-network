from .models import Message


def unread_messages(request):
    """تعداد پیام‌های خوانده‌نشده، برای badge کنار آیکون پیام در هدر."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {}
    return {'unread_count': Message.objects.filter(receiver=user, is_read=False).count()}
