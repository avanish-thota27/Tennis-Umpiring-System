import asyncio
import json
import math
import time
import uuid
from typing import List

import cv2
import numpy as np
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from aiortc.contrib.media import MediaBlackhole

court_length = 23.77
court_width = 8.23

net_y = court_length / 2.0

def mps_to_mph(mps): return mps * 2.2369362920544

# Broadcast WebSocket manager
class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

        async def connect(self, ws: WebSocket):
            await ws.accept()
            self.active.append(ws)

        def disconnect(self, ws: WebSocket):
            if ws in self.active:
                self.active.remove(ws)
        
        async def broadcast(self, message: dict):
            to_remove = []
            for ws in self.active:
                try:
                    await ws.send_text(json.dumps(message))
                except Exception:
                    to_remove.appemd(ws)
            for ws in to_remove:
                self.disconnect(ws)

manager = ConnectionManager()

class SimpleTracker:
    def __init__(self):
        self.prev = None
        self.history = []
        self.last_bounce_time = -999

    def update(self, pixel_xy, world_xy, t_s):
        speed_mps = 0.0
        if self.prev and world_xy[0] is not None and self.prev[0] is not None:
            dx = world_xy[0] - self.prev[0]
            dy = world_xy[1] - self.prev[1]
            dt = max(1e-6, t_s - self.prev[2])
            speed_mps = math.hypot(dx, dy) / dt
        self.prev = (world_xy[0], world_xy[1], t_s)
        self.history.append((world_xy[0], world_xy[1], t_s))
        if len(self.history) > 30:
            self.history.pop(0)
        return speed_mps
    
    def detect_bounce(self, t_s):
        if (t_s - self.last_bounce_time) < 0.2:
            return False
        
        if len(self.history) < 4:
            return False
        
        s = []
        for i in range(1, len(self.history)):
            x1, y1, t1 = self.history[i-1]
            x2, y2, t2 = self.history[i]
            if None in (x1, y1, x2, y2): continue
            dt = max(1e-6, t2-t1)
            s.append(math.hypot(x2-x1, y2-y1)/dt)
        if len(s) < 3: return False
        if s[-2] > 2.0 and s[-1] < 0.6 * s[-2]:
            self.last_bounce_time = t_s
            return True
        return False
    
tracker = SimpleTracker()

