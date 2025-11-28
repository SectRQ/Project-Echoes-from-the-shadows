import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer

CONNECTED_CLIENTS = set()

class AudioConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        CONNECTED_CLIENTS.add(self)
        client = self.scope.get('client')
        print("WS connected:", client)
        print("Total clients:", len(CONNECTED_CLIENTS))

    async def disconnect(self, close_code):
        if self in CONNECTED_CLIENTS:
            CONNECTED_CLIENTS.remove(self)
        print("WS disconnected:", self.scope.get('client'))
        print("Total clients:", len(CONNECTED_CLIENTS))

    async def receive(self, text_data=None, bytes_data=None):
        # extra logging
        client = self.scope.get('client')
        if text_data:
            print(f"Received text from {client}: {text_data[:100]}")
        if bytes_data:
            print(f"Received {len(bytes_data)} bytes from {client} — broadcasting to {len(CONNECTED_CLIENTS)-1} others")
        # broadcast to all except sender
        if bytes_data:
            for client_consumer in list(CONNECTED_CLIENTS):
                try:
                    if client_consumer is not self:
                        await client_consumer.send(bytes_data=bytes_data)
                except Exception as e:
                    print("Error sending to client:", e)
                    try:
                        CONNECTED_CLIENTS.remove(client_consumer)
                    except:
                        pass
