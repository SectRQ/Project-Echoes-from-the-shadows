import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
import json

CONNECTED_CLIENTS = {}   # { consumer: {"ip": "...", "agent": "..."} }


class AudioConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()

        client_ip = self.scope["client"][0]
        user_agent = self.scope["headers"]

        # Try reading user agent (optional)
        agent = "Unknown"
        for h in user_agent:
            if h[0] == b'user-agent':
                agent = h[1].decode()

        CONNECTED_CLIENTS[self] = {
            "ip": client_ip,
            "agent": agent[:50]  # truncate long strings
        }

        print("WS connected:", client_ip)
        print("Connected devices:", len(CONNECTED_CLIENTS))

        # broadcast updated list
        await self.broadcast_ip_list()

    async def disconnect(self, close_code):
        if self in CONNECTED_CLIENTS:
            del CONNECTED_CLIENTS[self]

        print("WS disconnected:", self.scope.get("client"))
        print("Connected devices:", len(CONNECTED_CLIENTS))

        await self.broadcast_ip_list()

    async def receive(self, text_data=None, bytes_data=None):
        # Broadcast audio between devices
        if bytes_data:
            for client in list(CONNECTED_CLIENTS.keys()):
                if client is not self:
                    try:
                        await client.send(bytes_data=bytes_data)
                    except:
                        pass

    async def broadcast_ip_list(self):
        """Send updated IP-address list to every client."""
        ip_list = [
            {
                "ip": data["ip"],
                "agent": data["agent"]
            }
            for data in CONNECTED_CLIENTS.values()
        ]

        message = json.dumps({
            "type": "ip_list",
            "devices": ip_list
        })

        for client in list(CONNECTED_CLIENTS.keys()):
            try:
                await client.send(text_data=message)
            except:
                pass
