import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

class ScannerConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.event_slug = self.scope["url_route"]["kwargs"]["event_slug"]
        self.room_group = f"scanner_{self.event_slug}"

        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        allowed = await self.user_can_access_event(user, self.event_slug)
        if not allowed:
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(self.room_group, self.channel_name)
        await self.accept()

        stats = await self.get_stats()
        await self.send(text_data=json.dumps({
            "type": "stats_update",
            **stats,
        }))

    async def disconnect(self, close_code):
        if hasattr(self, "room_group"):
            await self.channel_layer.group_discard(self.room_group, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                "type": "error",
                "message": "Invalid JSON"
            }))
            return

        if data.get("type") == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))

    async def scan_event(self, event):
        await self.send(text_data=json.dumps({
            "type": "scan_result",
            "result": event.get("result"),
            "holder_name": event.get("holder_name", ""),
            "ticket_type": event.get("ticket_type", ""),
            "reference": event.get("reference", ""),
            "gate": event.get("gate", "A"),
            "timestamp": event.get("timestamp", timezone.now().isoformat()),
        }))

    async def stats_broadcast(self, event):
        await self.send(text_data=json.dumps({
            "type": "stats_update",
            "valid": event.get("valid", 0),
            "invalid": event.get("invalid", 0),
            "already_used": event.get("already_used", 0),
            "capacity": event.get("capacity", 0),
            "fill_rate": event.get("fill_rate", 0),
        }))

    @database_sync_to_async
    def get_stats(self):
        from scanner.models import ScanLog
        from events.models import Event

        try:
            event = Event.objects.get(slug=self.event_slug)
            logs = ScanLog.objects.filter(event=event)
            return {
                "valid": logs.filter(result="valid").count(),
                "invalid": logs.filter(result="invalid").count(),
                "already_used": logs.filter(result="already_used").count(),
                "capacity": getattr(event, "total_capacity", 0),
                "fill_rate": getattr(event, "fill_rate", 0),
            }
        except Event.DoesNotExist:
            return {
                "valid": 0,
                "invalid": 0,
                "already_used": 0,
                "capacity": 0,
                "fill_rate": 0,
            }

    @database_sync_to_async
    def user_can_access_event(self, user, event_slug):
        from events.models import Event
        try:
            event = Event.objects.select_related("organizer").get(slug=event_slug)
        except Event.DoesNotExist:
            return False

        if user.is_superuser:
            return True

        return getattr(event, "organizer_id", None) == user.id