from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from social.models import User
from .models import Message


@login_required
def inbox(request):
    """لیست گفتگوها: آخرین پیام هر نفر + تعداد خوانده‌نشده‌ها."""
    me = request.user
    unread_map = {
        row['sender']: row['c']
        for row in Message.objects.filter(receiver=me, is_read=False).values('sender').annotate(c=Count('id'))
    }

    conversations = {}
    recent = (Message.objects.filter(Q(sender=me) | Q(receiver=me))
              .select_related('sender', 'receiver').order_by('-created')[:500])
    for msg in recent:
        other = msg.receiver if msg.sender_id == me.id else msg.sender
        if other.id not in conversations:
            conversations[other.id] = {
                'user': other,
                'last': msg,
                'unread': unread_map.get(other.id, 0),
            }
    return render(request, 'chat/inbox.html', {'conversations': list(conversations.values())})


@login_required
def unread_count(request):
    count = Message.objects.filter(receiver=request.user, is_read=False).count()
    return JsonResponse({'count': count})


@login_required
@require_POST
def mark_read(request, username):
    Message.objects.filter(sender__username=username, receiver=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'ok': True})


@login_required
@ensure_csrf_cookie
def chat_view(request, username):
    try:
        user_to_chat = User.objects.get(username=username)
    except User.DoesNotExist:
        raise Http404

    if not request.user.following.filter(pk=user_to_chat.pk).exists():
        return render(request, 'chat/access_denied.html', {'user': user_to_chat})

    # پیام‌های این طرف مقابل خوانده شد (قبل از render تا badge درست بیاد)
    Message.objects.filter(sender=user_to_chat, receiver=request.user, is_read=False).update(is_read=True)

    last_messages = (Message.objects
                     .filter(Q(sender=request.user, receiver=user_to_chat) |
                             Q(sender=user_to_chat, receiver=request.user))
                     .order_by('-created')[:50])
    history = [
        {'message': m.content, 'sender_id': m.sender_id, 'created': m.created.isoformat()}
        for m in reversed(list(last_messages))
    ]
    return render(request, 'chat/chat.html', {'user': user_to_chat, 'history': history})
