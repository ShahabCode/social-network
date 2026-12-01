from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import render

from social.models import User
from .models import Message


@login_required
def chat_view(request, username):
    try:
        user_to_chat = User.objects.get(username=username)
    except User.DoesNotExist:
        raise Http404("User not found...")

    # باید طرف مقابل را دنبال کرده باشی
    if not request.user.following.filter(pk=user_to_chat.pk).exists():
        return render(request, 'chat/access_denied.html', {'user': user_to_chat})

    # ۵۰ پیام آخر بین این دو نفر (در هر دو جهت)، جدیدترین‌ها اول
    last_messages = Message.objects.filter(
        Q(sender=request.user, receiver=user_to_chat) |
        Q(sender=user_to_chat, receiver=request.user)
    )[:50]

    # قدیمی ← جدید، آماده‌ی json_script
    history = [
        {
            'message': m.content,
            'sender_id': m.sender_id,
            'created': m.created.isoformat(),
        }
        for m in reversed(list(last_messages))
    ]

    return render(request, 'chat/chat.html', {'user': user_to_chat, 'history': history})