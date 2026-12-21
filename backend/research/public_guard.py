"""Small bounded guard for the single-worker public collection deployment."""
import asyncio
import hashlib
import hmac
import re
import secrets
import time

from starlette.responses import JSONResponse

PUBLIC_WRITE = re.compile(r"/api/surveys/[^/]+/(?:responses|start|withdraw|timed/[^/]+)")
MAX_BYTES = 1024 * 1024


class PublicCollectionGuard:
    def __init__(self, app):
        self.app = app
        self.key = secrets.token_bytes(32)
        self.window = -1
        self.peers = {}
        self.total = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or not PUBLIC_WRITE.fullmatch(scope["path"]):
            return await self.app(scope, receive, send)
        limit = 900 if "/timed/" in scope["path"] else 120
        window = int(time.monotonic() // 60)
        if window != self.window:
            self.peers.clear()
            self.total = 0
            self.window = window
        peer = (scope.get("client") or ("unknown", 0))[0].encode()
        bucket = (hmac.digest(self.key, peer, hashlib.sha256), limit)
        if self.total >= 4000 or self.peers.get(bucket, 0) >= limit:
            return await JSONResponse({"detail": "Too many requests. Try again shortly."}, 429,
                                      headers={"Retry-After": str(60 - int(time.monotonic()) % 60)})(scope, receive, send)
        self.total += 1
        self.peers[bucket] = self.peers.get(bucket, 0) + 1
        body = bytearray()
        try:
            async with asyncio.timeout(10):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    if len(body) + len(chunk) > MAX_BYTES:
                        return await JSONResponse({"detail": "Request is too large."}, 413)(scope, receive, send)
                    body.extend(chunk)
                    if not message.get("more_body"):
                        break
        except TimeoutError:
            return await JSONResponse({"detail": "The request took too long to upload."}, 408)(scope, receive, send)

        async def replay():
            nonlocal body
            if body is not None:
                message = {"type": "http.request", "body": bytes(body), "more_body": False}
                body = None
                return message
            return await receive()

        return await self.app(scope, replay, send)
