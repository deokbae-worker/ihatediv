"""
ihatediv WebSocket 서버
실시간 업데이트를 위한 WebSocket 연결 관리
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import List, Dict
import json


class ConnectionManager:
    """WebSocket 연결 관리"""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        """클라이언트 연결 수락"""
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        """클라이언트 연결 해제"""
        self.active_connections.remove(websocket)
    
    async def broadcast(self, message: dict):
        """모든 클라이언트에 메시지 전송"""
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"메시지 전송 실패: {e}")


# 전역 연결 관리자
manager = ConnectionManager()