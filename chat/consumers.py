import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from social.models import User
from .models import Message


MAX_MESSAGE_LENGTH = 1000


def get_group_name(user1_id, user2_id):
    low, high = sorted([user1_id, user2_id])
    return f'chat_{low}_{high}'


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            await self.close()
            return

        username = self.scope['url_route']['kwargs']['username']
        self.other_user = await self.get_user(username)
        if self.other_user is None:
            await self.close()
            return

        if not await self.is_following(self.other_user.id):
            await self.close()
            return

        self.group_name = get_group_name(self.user.id, self.other_user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data)
            message = str(data.get('message', '')).strip()
        except (TypeError, ValueError, AttributeError):
            return

        if not message or len(message) > MAX_MESSAGE_LENGTH:
            return

        created = await self.save_message(message)

        await self.channel_layer.group_send(
            self.group_name,
            {
                'type': 'chat_message',
                'message': message,
                'sender_id': self.user.id,
                'created': created,
            }
        )

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'message': event['message'],
            'sender_id': event['sender_id'],
            'created': event['created'],
        }))

    @database_sync_to_async
    def save_message(self, message):
        msg = Message.objects.create(
            sender_id=self.user.id,
            receiver_id=self.other_user.id,
            content=message,
        )
        return msg.created.isoformat()

    @database_sync_to_async
    def get_user(self, username):
        return User.objects.filter(username=username, is_active=True).first()

    @database_sync_to_async
    def is_following(self, other_user_id):
        return self.user.following.filter(pk=other_user_id).exists()