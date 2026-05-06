import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import AccessToken
from .models import ChatGroup, ChatMessage

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = await self.get_user_from_query_string()
        if not self.user:
            await self.close()
            return
            
        self.user_room_name = f"user_{self.user.id}"
        
        # Join personal room
        await self.channel_layer.group_add(
            self.user_room_name,
            self.channel_name
        )
        
        # Join group rooms
        self.group_ids = await self.get_user_group_ids()
        for group_id in self.group_ids:
            await self.channel_layer.group_add(
                f"group_{group_id}",
                self.channel_name
            )

        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'user_room_name'):
            await self.channel_layer.group_discard(
                self.user_room_name,
                self.channel_name
            )
        if hasattr(self, 'group_ids'):
            for group_id in self.group_ids:
                await self.channel_layer.group_discard(
                    f"group_{group_id}",
                    self.channel_name
                )

    async def receive(self, text_data):
        text_data_json = json.loads(text_data)
        message_type = text_data_json.get('type')
        data = text_data_json.get('data')

        if message_type == 'send_message':
            receiver_id = data.get('receiver_id')
            group_id = data.get('group_id')
            text = data.get('text')
            
            if not text:
                return
                
            # Save message
            msg = await self.save_message(text, receiver_id, group_id)
            if not msg:
                return

            response_data = {
                'id': msg.id,
                'text': msg.text,
                'timestamp': msg.timestamp.isoformat(),
                'sender': {'id': self.user.id, 'username': self.user.username},
                'receiver_id': receiver_id,
                'group_id': group_id
            }

            if group_id:
                await self.channel_layer.group_send(
                    f"group_{group_id}",
                    {
                        'type': 'chat_message',
                        'data': response_data
                    }
                )
            elif receiver_id:
                # Send to receiver
                await self.channel_layer.group_send(
                    f"user_{receiver_id}",
                    {
                        'type': 'chat_message',
                        'data': response_data
                    }
                )
                # Send back to sender
                await self.channel_layer.group_send(
                    self.user_room_name,
                    {
                        'type': 'chat_message',
                        'data': response_data
                    }
                )

    async def chat_message(self, event):
        data = event['data']
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'data': data
        }))
        
    @database_sync_to_async
    def get_user_from_query_string(self):
        try:
            query_string = self.scope['query_string'].decode()
            token_key = None
            for param in query_string.split('&'):
                if param.startswith('token='):
                    token_key = param.split('=')[1]
            if token_key:
                token = AccessToken(token_key)
                return User.objects.get(id=token['user_id'])
        except Exception as e:
            print(f"Auth error in websocket: {e}")
            pass
        return None
        
    @database_sync_to_async
    def get_user_group_ids(self):
        return list(self.user.chat_groups.values_list('id', flat=True))
        
    @database_sync_to_async
    def save_message(self, text, receiver_id, group_id):
        try:
            receiver = User.objects.get(id=receiver_id) if receiver_id else None
            group = ChatGroup.objects.get(id=group_id) if group_id else None
            
            # Simple permission check (can expand based on roles)
            if group and not self.user.is_superuser and not self.user.chat_groups.filter(id=group_id).exists() and group.creator != self.user:
                return None
                
            return ChatMessage.objects.create(
                sender=self.user,
                receiver=receiver,
                group=group,
                text=text
            )
        except Exception as e:
            print(f"Error saving message: {e}")
            return None
