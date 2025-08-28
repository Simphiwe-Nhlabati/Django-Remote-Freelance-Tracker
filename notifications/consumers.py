import json
from channels.generic.websocket import AsyncJsonWebsocketConsumer


class NotificationsConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get('user')
        if user is None or not user.is_authenticated:
            await self.close()
            return
        self.user_group = f"user_{user.id}_notifications"
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'user_group'):
            await self.channel_layer.group_discard(self.user_group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        # Echo or ignore; clients typically don't send messages in this flow
        await self.send_json({"type": "ack", "payload": content})

    async def notify(self, event):
        # event is expected to have 'payload'
        await self.send_json(event.get('payload', {}))
