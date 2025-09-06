import asyncio
import json
import math
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import Dict, List

from models import SessionManager, Session, Problem
from problems import create_problem

# --- FastAPI 앱 및 관리자 초기화 ---
app = FastAPI()
session_manager = SessionManager()


class ConnectionManager:
    """세션별 WebSocket 연결을 관리하는 클래스"""

    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    def add_connection(self, session_id: str, websocket: WebSocket):
        """연결 목록에 웹소켓을 추가합니다."""
        if session_id not in self.active_connections:
            self.active_connections[session_id] = []
        self.active_connections[session_id].append(websocket)

    def disconnect(self, session_id: str, websocket: WebSocket):
        if session_id in self.active_connections and websocket in self.active_connections[session_id]:
            self.active_connections[session_id].remove(websocket)

    async def broadcast(self, session_id: str, message: dict):
        if session_id in self.active_connections:
            for connection in self.active_connections[session_id]:
                await connection.send_text(json.dumps(message))


connection_manager = ConnectionManager()
current_round_submissions: Dict[str, Dict[str, float]] = {}


async def run_game_session(session_id: str):
    """특정 세션의 전체 게임 루프를 비동기적으로 실행"""
    session = session_manager.get_session(session_id)
    if not session or session.game_state == 'playing':
        return

    session.game_state = 'playing'
    session.problems = [create_problem() for _ in range(5)]
    await connection_manager.broadcast(session_id, {"type": "game_started", "total_rounds": len(session.problems)})

    await asyncio.sleep(2)

    for i, problem in enumerate(session.problems):
        session.current_problem_index = i
        current_round_submissions[session_id] = {}

        await connection_manager.broadcast(session_id, {
            "type": "new_problem",
            "round": i + 1,
            "question": problem.question
        })

        await asyncio.sleep(15)

        results = []
        correct_answer = problem.answer
        for player in session.players:
            submitted_answer = current_round_submissions[session_id].get(player.player_id)
            score_this_round = 0
            if submitted_answer is not None:
                try:
                    epsilon = 1e-9
                    log_diff = abs(math.log(correct_answer + epsilon) - math.log(submitted_answer + epsilon))
                    score_this_round = round(1000 * math.exp(-3 * log_diff))
                except (ValueError, TypeError):
                    score_this_round = 0
                player.score += score_this_round

            results.append({
                "name": player.name,
                "submitted_answer": submitted_answer,
                "score_this_round": score_this_round,
                "total_score": player.score,
            })

        results.sort(key=lambda x: x["total_score"], reverse=True)
        await connection_manager.broadcast(session_id, {
            "type": "round_end",
            "correct_answer": correct_answer,
            "results": results
        })

        if i < len(session.problems) - 1:
            await asyncio.sleep(5)

    session.game_state = 'finished'
    final_scores = [{"name": p.name, "score": p.score} for p in session.players]
    final_scores.sort(key=lambda x: x["score"], reverse=True)
    await connection_manager.broadcast(session_id, {"type": "game_over", "final_scores": final_scores})


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    # 1. 먼저 연결을 수락합니다.
    await websocket.accept()

    session_id = None
    player = None
    session = None

    try:
        # 2. 첫 메시지를 받아 세션을 설정합니다. (방 생성 또는 참가)
        initial_data = await websocket.receive_text()
        message = json.loads(initial_data)
        action = message.get("action")

        if action == "create_session":
            name = message.get("name", "Host")
            session = session_manager.create_session()
            session_id = session.session_id
            player = session.add_player(name)

            connection_manager.add_connection(session_id, websocket)
            await websocket.send_text(json.dumps({
                "type": "session_created",
                "session_id": session_id,
                "player_id": player.player_id
            }))
            # 초기 플레이어 정보를 바로 전송
            await connection_manager.broadcast(session_id, {
                "type": "player_update",
                "players": [{"name": p.name, "score": p.score} for p in session.players]
            })

        elif action == "join_session":
            name = message.get("name", "Guest")
            session_id = message.get("session_id")
            session = session_manager.get_session(session_id)
            if session and session.game_state == 'waiting':
                player = session.add_player(name)
                connection_manager.add_connection(session_id, websocket)
                await websocket.send_text(json.dumps({
                    "type": "session_joined",
                    "session_id": session_id,
                    "player_id": player.player_id
                }))
                await connection_manager.broadcast(session_id, {
                    "type": "player_update",
                    "players": [{"name": p.name, "score": p.score} for p in session.players]
                })
            else:
                # 세션이 없거나 이미 시작된 경우
                error_msg = "Session not found" if not session else "Game has already started"
                await websocket.send_text(json.dumps({"type": "error", "message": error_msg}))
                await websocket.close()
                return

        else:
            # 첫 액션이 유효하지 않은 경우
            await websocket.close()
            return

        # 3. 세션 설정 후, 게임 시작/답변 제출 등 다음 메시지들을 처리합니다.
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            action = message.get("action")

            if action == "start_game" and session_id:
                asyncio.create_task(run_game_session(session_id))

            elif action == "submit_answer" and session_id and player:
                answer = float(message.get("answer"))
                if session_id in current_round_submissions:
                    current_round_submissions[session_id][player.player_id] = answer

    except WebSocketDisconnect:
        print(f"클라이언트 연결 해제: {player.name if player else 'Unknown'}")

    finally:
        # 연결이 어떤 이유로든 끊겼을 때 정리합니다.
        if session_id:
            connection_manager.disconnect(session_id, websocket)
            # (선택) 플레이어가 나갔다는 것을 다른 사람들에게 알림
            if player and session:
                session.players.remove(player)
                await connection_manager.broadcast(session_id, {
                    "type": "player_update",
                    "players": [{"name": p.name, "score": p.score} for p in session.players]
                })