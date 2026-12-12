import itertools
from datetime import datetime, timedelta

from channels.testing import WebsocketCommunicator
from django.contrib import admin
from django.contrib.auth.models import AnonymousUser
from django.test import (Client, RequestFactory, TestCase, TransactionTestCase,
                         override_settings)
from django.urls import resolve, reverse
from django.utils import timezone

from social.models import Contact, User
from . import views
from .admin import MessageAdmin
from .consumers import MAX_MESSAGE_LENGTH, ChatConsumer, get_group_name
from .context_processors import unread_messages
from .models import Message
from .routing import websocket_urlpatterns

PASSWORD = 'Str0ng-pass-123'
_counter = itertools.count(1)


# ---------------------------------------------------------------- helpers

def make_user(username, **extra):
    n = next(_counter)
    extra.setdefault('phone', f'0935{n:07d}')
    extra.setdefault('email', f'{username}@example.com')
    return User.objects.create_user(username=username, password=PASSWORD, **extra)


def follow(follower, followed):
    return Contact.objects.create(user_from=follower, user_to=followed)


def send(sender, receiver, text='سلام', *, is_read=False, age=0):
    """پیام می‌سازد؛ age (دقیقه) هرچی بزرگ‌تر یعنی قدیمی‌تر (ترتیب قطعی، مستقل از ساعت سیستم)."""
    msg = Message.objects.create(sender=sender, receiver=receiver, content=text, is_read=is_read)
    Message.objects.filter(pk=msg.pk).update(created=timezone.now() - timedelta(minutes=age))
    msg.refresh_from_db()
    return msg


def login_redirect(url):
    return f"{reverse('social:login')}?next={url}"


# ---------------------------------------------------------------- model

class MessageModelTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.sara = make_user('sara')

    def test_defaults(self):
        msg = Message.objects.create(sender=self.ali, receiver=self.sara, content='سلام')
        self.assertFalse(msg.is_read)
        self.assertIsNotNone(msg.created)

    def test_str_is_first_ten_characters(self):
        msg = Message.objects.create(sender=self.ali, receiver=self.sara, content='a' * 30)
        self.assertEqual(str(msg), 'a' * 10)

    def test_ordering_newest_first(self):
        old = send(self.ali, self.sara, 'قدیمی', age=10)
        new = send(self.ali, self.sara, 'جدید', age=1)
        self.assertEqual(list(Message.objects.all()), [new, old])

    def test_related_names(self):
        msg = send(self.ali, self.sara)
        self.assertEqual(list(self.ali.sent_messages.all()), [msg])
        self.assertEqual(list(self.sara.received_messages.all()), [msg])
        self.assertEqual(self.ali.received_messages.count(), 0)

    def test_deleting_user_deletes_messages(self):
        send(self.ali, self.sara)
        self.sara.delete()
        self.assertEqual(Message.objects.count(), 0)

    def test_verbose_names(self):
        self.assertEqual(Message._meta.verbose_name, 'پیام')
        self.assertEqual(Message._meta.verbose_name_plural, 'پیام‌ها')


# ---------------------------------------------------------------- context processor

class UnreadContextProcessorTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.ali = make_user('ali')
        self.sara = make_user('sara')

    def request_for(self, user):
        request = self.factory.get('/')
        request.user = user
        return request

    def test_anonymous_gets_nothing(self):
        self.assertEqual(unread_messages(self.request_for(AnonymousUser())), {})

    def test_request_without_user_gets_nothing(self):
        self.assertEqual(unread_messages(self.factory.get('/')), {})

    def test_counts_only_unread_received_messages(self):
        send(self.sara, self.ali)                    # خوانده‌نشده برای علی
        send(self.sara, self.ali)                    # خوانده‌نشده برای علی
        send(self.sara, self.ali, is_read=True)      # خوانده‌شده
        send(self.ali, self.sara)                    # ارسالیِ خودِ علی
        self.assertEqual(unread_messages(self.request_for(self.ali)), {'unread_count': 2})
        self.assertEqual(unread_messages(self.request_for(self.sara)), {'unread_count': 1})

    def test_zero_when_nothing_unread(self):
        self.assertEqual(unread_messages(self.request_for(self.ali)), {'unread_count': 0})

    def test_badge_is_rendered_in_pages(self):
        for _ in range(3):
            send(self.sara, self.ali)
        self.client.force_login(self.ali)
        response = self.client.get(reverse('social:user_list'))
        self.assertEqual(response.context['unread_count'], 3)
        self.assertContains(response, 'data-unread-badge')

    def test_badge_is_hidden_when_no_unread(self):
        self.client.force_login(self.ali)
        response = self.client.get(reverse('social:user_list'))
        self.assertContains(response, 'data-unread-badge')
        self.assertContains(response, 'translate-middle d-none')


# ---------------------------------------------------------------- urls

class ChatUrlTests(TestCase):
    def test_reverse_and_resolve(self):
        cases = [('inbox', []), ('unread_count', []), ('mark_read', ['ali']), ('chat_view', ['ali'])]
        for name, args in cases:
            with self.subTest(name=name):
                path = reverse(f'chat:{name}', args=args)
                self.assertEqual(resolve(path).view_name, f'chat:{name}')

    def test_views_are_wired(self):
        self.assertIs(resolve(reverse('chat:inbox')).func, views.inbox)
        self.assertIs(resolve(reverse('chat:unread_count')).func, views.unread_count)
        self.assertIs(resolve(reverse('chat:mark_read', args=['ali'])).func, views.mark_read)
        self.assertIs(resolve(reverse('chat:chat_view', args=['ali'])).func, views.chat_view)

    def test_fixed_pages_are_not_captured_by_username_route(self):
        # "unread-count" نباید به عنوان username برای chat_view تفسیر بشه
        match = resolve(reverse('chat:unread_count'))
        self.assertEqual(match.url_name, 'unread_count')

    def test_urls_live_under_chat_with_slash(self):
        # در social_network/urls.py باید path('chat/', ...) باشه (نه 'chat' بدون اسلش)؛
        # با 'chat' آدرس‌ها می‌شن /chatali/ و /chatunread-count/
        self.assertEqual(reverse('chat:inbox'), '/chat/')
        self.assertEqual(reverse('chat:chat_view', args=['ali']), '/chat/ali/')
        self.assertEqual(reverse('chat:unread_count'), '/chat/unread-count/')
        self.assertEqual(reverse('chat:mark_read', args=['ali']), '/chat/read/ali/')

    def test_websocket_route(self):
        match = websocket_urlpatterns[0].pattern.match('ws/chat/ali/')
        self.assertIsNotNone(match)
        self.assertEqual(match[2], {'username': 'ali'})
        self.assertIsNone(websocket_urlpatterns[0].pattern.match('ws/chat/'))


# ---------------------------------------------------------------- chat page

class ChatViewTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.bob = make_user('bob')
        self.carol = make_user('carol')
        follow(self.ali, self.bob)
        self.url = reverse('chat:chat_view', args=['bob'])

    def test_login_required(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, login_redirect(self.url), fetch_redirect_response=False)

    def test_unknown_user_is_404(self):
        self.client.force_login(self.ali)
        self.assertEqual(self.client.get(reverse('chat:chat_view', args=['nobody'])).status_code, 404)

    def test_cannot_chat_with_user_you_do_not_follow(self):
        self.client.force_login(self.ali)
        response = self.client.get(reverse('chat:chat_view', args=['carol']))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'chat/access_denied.html')
        self.assertTemplateNotUsed(response, 'chat/chat.html')

    def test_follow_rule_is_one_directional(self):
        # بوب علی رو دنبال نمی‌کنه، پس بوب نمی‌تونه با علی چت کنه
        self.client.force_login(self.bob)
        response = self.client.get(reverse('chat:chat_view', args=['ali']))
        self.assertTemplateUsed(response, 'chat/access_denied.html')

    def test_chat_page_for_followed_user(self):
        self.client.force_login(self.ali)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'chat/chat.html')
        self.assertEqual(response.context['user'], self.bob)
        self.assertEqual(response.context['history'], [])

    def test_csrf_cookie_is_set(self):
        self.client.force_login(self.ali)
        response = self.client.get(self.url)
        self.assertIn('csrftoken', response.cookies)

    def test_history_has_both_directions_oldest_first(self):
        send(self.ali, self.bob, 'یک', age=30)
        send(self.bob, self.ali, 'دو', age=20)
        send(self.ali, self.bob, 'سه', age=10)
        self.client.force_login(self.ali)
        history = self.client.get(self.url).context['history']
        self.assertEqual([h['message'] for h in history], ['یک', 'دو', 'سه'])
        self.assertEqual([h['sender_id'] for h in history], [self.ali.id, self.bob.id, self.ali.id])

    def test_history_item_format(self):
        send(self.ali, self.bob, 'سلام')
        self.client.force_login(self.ali)
        item = self.client.get(self.url).context['history'][0]
        self.assertEqual(set(item), {'message', 'sender_id', 'created'})
        datetime.fromisoformat(item['created'])  # ISO معتبر باشه

    def test_history_excludes_other_conversations(self):
        follow(self.ali, self.carol)
        send(self.ali, self.carol, 'خصوصی با کارول')
        send(self.carol, self.bob, 'بین کارول و بوب')
        send(self.ali, self.bob, 'پیام درست')
        self.client.force_login(self.ali)
        history = self.client.get(self.url).context['history']
        self.assertEqual([h['message'] for h in history], ['پیام درست'])

    def test_history_is_limited_to_last_fifty(self):
        for i in range(55):
            send(self.ali, self.bob, f'm{i}', age=100 - i)
        self.client.force_login(self.ali)
        history = self.client.get(self.url).context['history']
        self.assertEqual(len(history), 50)
        self.assertEqual(history[0]['message'], 'm5')
        self.assertEqual(history[-1]['message'], 'm54')

    def test_opening_chat_marks_incoming_messages_as_read(self):
        incoming = send(self.bob, self.ali, 'از بوب')
        outgoing = send(self.ali, self.bob, 'از علی')
        other = send(self.carol, self.ali, 'از کارول')
        self.client.force_login(self.ali)
        self.client.get(self.url)
        incoming.refresh_from_db()
        outgoing.refresh_from_db()
        other.refresh_from_db()
        self.assertTrue(incoming.is_read)
        self.assertFalse(outgoing.is_read)   # پیام ارسالی من به بوب دست نخورده
        self.assertFalse(other.is_read)      # پیام کارول خونده نشده

    def test_badge_count_is_already_updated_when_chat_renders(self):
        send(self.bob, self.ali)
        self.client.force_login(self.ali)
        response = self.client.get(self.url)
        self.assertEqual(response.context['unread_count'], 0)

    def test_access_denied_does_not_mark_messages_read(self):
        msg = send(self.carol, self.ali)
        self.client.force_login(self.ali)
        self.client.get(reverse('chat:chat_view', args=['carol']))
        msg.refresh_from_db()
        self.assertFalse(msg.is_read)


class InboxViewTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.bob = make_user('bob')
        self.carol = make_user('carol')
        self.dave = make_user('dave')
        self.url = reverse('chat:inbox')

    def test_login_required(self):
        self.assertRedirects(self.client.get(self.url), login_redirect(self.url), fetch_redirect_response=False)

    def test_empty_inbox(self):
        self.client.force_login(self.ali)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'chat/inbox.html')
        self.assertEqual(response.context['conversations'], [])
        self.assertContains(response, 'هنوز گفتگویی ندارید')

    def test_one_row_per_person_with_last_message_and_unread_count(self):
        send(self.bob, self.ali, 'قدیمی از بوب', age=50)
        send(self.bob, self.ali, 'آخرین از بوب', age=40)
        send(self.ali, self.carol, 'از علی به کارول', age=30)
        send(self.carol, self.ali, 'پاسخ کارول', age=20, is_read=True)
        send(self.dave, self.bob, 'بی‌ربط به علی', age=10)
        self.client.force_login(self.ali)
        conversations = self.client.get(self.url).context['conversations']

        self.assertEqual([c['user'] for c in conversations], [self.carol, self.bob])  # جدیدترین اول
        carol_row, bob_row = conversations
        self.assertEqual(carol_row['last'].content, 'پاسخ کارول')
        self.assertEqual(carol_row['unread'], 0)
        self.assertEqual(bob_row['last'].content, 'آخرین از بوب')
        self.assertEqual(bob_row['unread'], 2)

    def test_my_own_messages_are_not_unread(self):
        send(self.ali, self.bob, 'ارسالی من')
        self.client.force_login(self.ali)
        conversations = self.client.get(self.url).context['conversations']
        self.assertEqual(len(conversations), 1)
        self.assertEqual(conversations[0]['unread'], 0)
        self.assertEqual(conversations[0]['user'], self.bob)

    def test_conversation_links_to_chat_page(self):
        send(self.bob, self.ali)
        self.client.force_login(self.ali)
        response = self.client.get(self.url)
        self.assertContains(response, reverse('chat:chat_view', args=['bob']))


class UnreadCountViewTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.bob = make_user('bob')
        self.url = reverse('chat:unread_count')

    def test_login_required(self):
        self.assertRedirects(self.client.get(self.url), login_redirect(self.url), fetch_redirect_response=False)

    def test_returns_count(self):
        send(self.bob, self.ali)
        send(self.bob, self.ali)
        send(self.bob, self.ali, is_read=True)
        send(self.ali, self.bob)
        self.client.force_login(self.ali)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'count': 2})

    def test_zero(self):
        self.client.force_login(self.ali)
        self.assertEqual(self.client.get(self.url).json(), {'count': 0})


class MarkReadViewTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.bob = make_user('bob')
        self.carol = make_user('carol')
        self.url = reverse('chat:mark_read', args=['bob'])

    def test_login_required(self):
        send(self.bob, self.ali)
        response = self.client.post(self.url)
        self.assertRedirects(response, login_redirect(self.url), fetch_redirect_response=False)
        self.assertEqual(Message.objects.filter(is_read=True).count(), 0)

    def test_get_not_allowed(self):
        self.client.force_login(self.ali)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_marks_only_messages_from_that_user_to_me(self):
        from_bob = send(self.bob, self.ali)
        from_carol = send(self.carol, self.ali)
        to_bob = send(self.ali, self.bob)
        bob_to_carol = send(self.bob, self.carol)
        self.client.force_login(self.ali)
        response = self.client.post(self.url)
        self.assertEqual(response.json(), {'ok': True})
        for msg in (from_bob, from_carol, to_bob, bob_to_carol):
            msg.refresh_from_db()
        self.assertTrue(from_bob.is_read)
        self.assertFalse(from_carol.is_read)
        self.assertFalse(to_bob.is_read)
        self.assertFalse(bob_to_carol.is_read)

    def test_unknown_username_is_harmless(self):
        send(self.bob, self.ali)
        self.client.force_login(self.ali)
        response = self.client.post(reverse('chat:mark_read', args=['nobody']))
        self.assertEqual(response.json(), {'ok': True})
        self.assertEqual(Message.objects.filter(is_read=True).count(), 0)


# ---------------------------------------------------------------- admin

class MessageAdminTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser(username='boss', password=PASSWORD, email='boss@example.com')
        self.ali = make_user('ali')
        self.bob = make_user('bob')
        self.client.force_login(self.boss)

    def test_changelist_with_search_and_filter(self):
        send(self.ali, self.bob, 'سلام بوب')
        url = reverse('admin:chat_message_changelist')
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get(url, {'q': 'سلام'}), 'سلام بوب')
        self.assertEqual(self.client.get(url, {'q': 'ali'}).status_code, 200)
        self.assertEqual(self.client.get(url, {'is_read__exact': '0'}).status_code, 200)

    def test_short_content_is_truncated_to_forty(self):
        msg = send(self.ali, self.bob, 'x' * 100)
        model_admin = MessageAdmin(Message, admin.site)
        self.assertEqual(model_admin.short_content(msg), 'x' * 40)

    def test_change_page(self):
        msg = send(self.ali, self.bob)
        self.assertEqual(self.client.get(reverse('admin:chat_message_change', args=[msg.pk])).status_code, 200)


# ---------------------------------------------------------------- consumer helpers

class GroupNameTests(TestCase):
    def test_is_symmetric(self):
        self.assertEqual(get_group_name(3, 7), get_group_name(7, 3))

    def test_format(self):
        self.assertEqual(get_group_name(7, 3), 'chat_3_7')

    def test_different_pairs_get_different_groups(self):
        self.assertNotEqual(get_group_name(1, 2), get_group_name(1, 3))


# ---------------------------------------------------------------- WebSocket consumer

IN_MEMORY_LAYER = {'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}}


@override_settings(CHANNEL_LAYERS=IN_MEMORY_LAYER)
class ChatConsumerTests(TransactionTestCase):
    """TransactionTestCase لازمه چون consumer با database_sync_to_async توی thread جدا به دیتابیس وصل می‌شه."""

    def setUp(self):
        self.alice = make_user('alice')
        self.bob = make_user('bob')
        self.carol = make_user('carol')
        follow(self.alice, self.bob)
        follow(self.bob, self.alice)
        follow(self.carol, self.bob)

    def communicator(self, user, username):
        comm = WebsocketCommunicator(ChatConsumer.as_asgi(), f'/ws/chat/{username}/')
        comm.scope['user'] = user
        comm.scope['url_route'] = {'kwargs': {'username': username}}
        return comm

    # ---- connect rules

    async def test_anonymous_is_rejected(self):
        comm = self.communicator(AnonymousUser(), 'bob')
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_unknown_user_is_rejected(self):
        comm = self.communicator(self.alice, 'nobody')
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_inactive_user_is_rejected(self):
        self.bob.is_active = False
        await self.bob.asave()
        comm = self.communicator(self.alice, 'bob')
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_not_following_is_rejected(self):
        comm = self.communicator(self.alice, 'carol')
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_following_user_can_connect(self):
        comm = self.communicator(self.alice, 'bob')
        connected, _ = await comm.connect()
        self.assertTrue(connected)
        await comm.disconnect()

    # ---- messaging

    async def test_message_reaches_both_participants_and_is_saved(self):
        a = self.communicator(self.alice, 'bob')
        b = self.communicator(self.bob, 'alice')
        self.assertTrue((await a.connect())[0])
        self.assertTrue((await b.connect())[0])

        await a.send_json_to({'message': 'سلام بوب'})
        got_a = await a.receive_json_from()
        got_b = await b.receive_json_from()

        for got in (got_a, got_b):
            self.assertEqual(got['message'], 'سلام بوب')
            self.assertEqual(got['sender_id'], self.alice.id)
            datetime.fromisoformat(got['created'])

        self.assertEqual(await Message.objects.acount(), 1)
        saved = await Message.objects.afirst()
        self.assertEqual(saved.sender_id, self.alice.id)
        self.assertEqual(saved.receiver_id, self.bob.id)
        self.assertEqual(saved.content, 'سلام بوب')
        self.assertFalse(saved.is_read)

        await a.disconnect()
        await b.disconnect()

    async def test_reply_direction(self):
        a = self.communicator(self.alice, 'bob')
        b = self.communicator(self.bob, 'alice')
        await a.connect()
        await b.connect()

        await b.send_json_to({'message': 'جواب'})
        await a.receive_json_from()
        await b.receive_json_from()

        saved = await Message.objects.afirst()
        self.assertEqual(saved.sender_id, self.bob.id)
        self.assertEqual(saved.receiver_id, self.alice.id)

        await a.disconnect()
        await b.disconnect()

    async def test_message_is_saved_even_if_receiver_is_offline(self):
        a = self.communicator(self.alice, 'bob')
        await a.connect()
        await a.send_json_to({'message': 'وقتی نیستی'})
        await a.receive_json_from()
        self.assertEqual(await Message.objects.acount(), 1)
        await a.disconnect()

    async def test_message_is_stripped(self):
        a = self.communicator(self.alice, 'bob')
        await a.connect()
        await a.send_json_to({'message': '   سلام   '})
        got = await a.receive_json_from()
        self.assertEqual(got['message'], 'سلام')
        await a.disconnect()

    async def test_html_is_passed_through_as_plain_text(self):
        # escape کردن کار فرانته (textContent)؛ سرور متن رو دست‌نخورده نگه می‌داره
        a = self.communicator(self.alice, 'bob')
        await a.connect()
        payload = '<script>alert(1)</script>'
        await a.send_json_to({'message': payload})
        self.assertEqual((await a.receive_json_from())['message'], payload)
        await a.disconnect()

    async def test_max_length_boundary(self):
        a = self.communicator(self.alice, 'bob')
        await a.connect()
        await a.send_json_to({'message': 'ا' * MAX_MESSAGE_LENGTH})
        got = await a.receive_json_from()
        self.assertEqual(len(got['message']), MAX_MESSAGE_LENGTH)
        await a.disconnect()

    async def test_too_long_message_is_ignored(self):
        a = self.communicator(self.alice, 'bob')
        await a.connect()
        await a.send_json_to({'message': 'ا' * (MAX_MESSAGE_LENGTH + 1)})
        self.assertTrue(await a.receive_nothing(timeout=0.2))
        self.assertEqual(await Message.objects.acount(), 0)
        await a.disconnect()

    async def test_empty_and_whitespace_messages_are_ignored(self):
        a = self.communicator(self.alice, 'bob')
        await a.connect()
        for text in ('', '   ', '\n\t'):
            await a.send_json_to({'message': text})
        await a.send_json_to({})
        self.assertTrue(await a.receive_nothing(timeout=0.2))
        self.assertEqual(await Message.objects.acount(), 0)
        await a.disconnect()

    async def test_malformed_payloads_are_ignored(self):
        a = self.communicator(self.alice, 'bob')
        await a.connect()
        for raw in ('not json', '[1, 2]', '"just a string"', 'null', '123'):
            await a.send_to(text_data=raw)
        self.assertTrue(await a.receive_nothing(timeout=0.2))
        self.assertEqual(await Message.objects.acount(), 0)
        await a.disconnect()

    async def test_other_conversations_do_not_receive_the_message(self):
        a = self.communicator(self.alice, 'bob')
        carol = self.communicator(self.carol, 'bob')
        await a.connect()
        self.assertTrue((await carol.connect())[0])

        await a.send_json_to({'message': 'فقط برای بوب'})
        await a.receive_json_from()
        self.assertTrue(await carol.receive_nothing(timeout=0.2))

        await a.disconnect()
        await carol.disconnect()

    async def test_after_disconnect_no_more_messages_are_delivered(self):
        a = self.communicator(self.alice, 'bob')
        b = self.communicator(self.bob, 'alice')
        await a.connect()
        await b.connect()
        await b.disconnect()

        await a.send_json_to({'message': 'بعد از رفتن بوب'})
        await a.receive_json_from()
        self.assertEqual(await Message.objects.acount(), 1)
        await a.disconnect()


# ---------------------------------------------------------------- full stack (asgi.py → routing → consumer)

@override_settings(CHANNEL_LAYERS=IN_MEMORY_LAYER)
class AsgiRoutingTests(TransactionTestCase):
    def setUp(self):
        self.alice = make_user('alice')
        self.bob = make_user('bob')
        follow(self.alice, self.bob)
        client = Client()
        client.force_login(self.alice)
        self.session_id = client.cookies['sessionid'].value

    def comm(self, *, origin=b'http://testserver', cookie=True, path='/ws/chat/bob/'):
        from social_network.asgi import application
        headers = [(b'origin', origin)]
        if cookie:
            headers.append((b'cookie', f'sessionid={self.session_id}'.encode()))
        return WebsocketCommunicator(application, path, headers=headers)

    async def test_logged_in_user_with_valid_origin_connects(self):
        comm = self.comm()
        connected, _ = await comm.connect()
        self.assertTrue(connected)
        await comm.send_json_to({'message': 'از طریق کل استک'})
        self.assertEqual((await comm.receive_json_from())['message'], 'از طریق کل استک')
        await comm.disconnect()

    async def test_request_without_session_is_rejected(self):
        comm = self.comm(cookie=False)
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_foreign_origin_is_rejected_even_with_valid_session(self):
        comm = self.comm(origin=b'http://evil.example')
        connected, _ = await comm.connect()
        self.assertFalse(connected)
