import random
import math
import string
import uuid
from dataclasses import dataclass, field
from typing import List, Dict

import math
from typing import List, Union

# --- 연산자 정의 ---
# 연산자의 키, 문제 표시 형태(genForm), Python 계산 형태(pyForm)를 정의합니다.
OPERATORS = {
    # 함수
    "sqrt": {"genForm": "√", "pyForm": "math.sqrt"},
    "e^": {"genForm": "e^", "pyForm": "math.exp"},
    "log10": {"genForm": "log₁₀", "pyForm": "math.log10"},
    "ln": {"genForm": "ln", "pyForm": "math.log"},
    "!": {"genForm": "!", "pyForm": "math.factorial"},

    # 괄호
    "(": {"genForm": "(", "pyForm": "("},
    ")": {"genForm": ")", "pyForm": ")"},

    # 기본 연산
    "+": {"genForm": "+", "pyForm": "+"},
    "-": {"genForm": "-", "pyForm": "-"},
    "*": {"genForm": "×", "pyForm": "*"},
    "/": {"genForm": "÷", "pyForm": "/"},
    "^": {"genForm": "^", "pyForm": "**"},  # 거듭제곱

    # 상수
    "pi": {"genForm": "π", "pyForm": "math.pi"},
}


# --- 부모 클래스 및 자식 클래스 정의 ---

class ExpressionComponent:
    """모든 수식 구성요소(숫자, 연산자)의 부모 클래스"""

    def __init__(self, gen_form: str, py_form: str):
        self.genForm = gen_form
        self.pyForm = py_form


class Number(ExpressionComponent):
    """숫자를 나타내는 클래스"""

    def __init__(self, value: Union[int, float]):
        self.value = value
        # 숫자의 경우, genForm과 pyForm은 동일하게 숫자의 문자열 형태입니다.
        super().__init__(str(value), str(value))


class Operator(ExpressionComponent):
    """연산자를 나타내는 클래스"""

    def __init__(self, op_key: str):
        if op_key not in OPERATORS:
            raise ValueError(f"정의되지 않은 연산자입니다: {op_key}")

        op_data = OPERATORS[op_key]
        self.key = op_key
        # OPERATORS 딕셔너리에서 genForm과 pyForm 값을 가져와 초기화합니다.
        super().__init__(op_data["genForm"], op_data["pyForm"])

# --- 1. 문제 (Problem) 클래스 ---
# 각 문제의 수식(question)과 정답(answer)을 저장합니다.


class Problem:
    def __init__(self, expression: List[Union[Operator, Number]]):
        """
        수식 구성요소 리스트를 받아 문제 객체를 생성합니다.
        - expression: Operator와 Number 객체로 이루어진 리스트
        """
        if not expression:
            raise ValueError("수식 리스트는 비어있을 수 없습니다.")

        self.expression: List[Union[Operator, Number]] = expression

        # genForm을 조합하여 플레이어에게 보여줄 문제 문자열 생성
        self.question: str = "".join([comp.genForm for comp in self.expression])

        # pyForm을 조합하여 Python이 계산할 수 있는 코드 문자열 생성
        eval_str: str = "".join([comp.pyForm for comp in self.expression])

        # eval()을 사용하여 정답 계산
        try:
            self.answer: float = float(eval(eval_str, {"math": math}))
        except Exception as e:
            print(f"수식 계산 오류: {eval_str}")
            raise e

    def __repr__(self) -> str:
        """객체를 출력할 때 문제와 정답을 보기 좋게 표시합니다."""
        return f"Problem(question='{self.question}', answer={self.answer:.4f})"


# --- 2. 플레이어 (Player) 클래스 ---
# 게임에 참여하는 각 플레이어의 정보를 저장합니다.
# 세션마다 고유한 ID와 이름, 점수를 가집니다.

@dataclass
class Player:
    name: str
    player_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    score: int = 0


# --- 3. 세션 (Session) 클래스 ---
# 하나의 게임 방(Room)에 해당합니다.
# 플레이어 목록, 문제 목록, 현재 게임 상태 등을 관리합니다.

@dataclass
class Session:
    session_id: str
    players: List[Player] = field(default_factory=list)
    problems: List[Problem] = field(default_factory=list)
    current_problem_index: int = -1
    # 게임 상태: 'waiting', 'playing', 'finished'
    game_state: str = 'waiting'

    def add_player(self, name: str) -> Player:
        """세션에 새로운 플레이어를 추가합니다."""
        player = Player(name=name)
        self.players.append(player)
        return player

    def start_game(self):
        """게임을 시작하고 첫 번째 문제를 준비합니다."""
        if self.problems:
            self.game_state = 'playing'
            self.current_problem_index = 0

    def get_current_problem(self) -> Problem | None:
        """현재 풀고 있는 문제를 반환합니다."""
        if self.game_state == 'playing' and 0 <= self.current_problem_index < len(self.problems):
            return self.problems[self.current_problem_index]
        return None


# --- 4. 세션 관리자 (SessionManager) 클래스 ---
# 모든 활성 세션을 관리하는 싱글톤 역할을 합니다.
# 새로운 세션을 생성하거나 기존 세션을 찾을 때 사용합니다.

class SessionManager:
    def __init__(self):
        # {세션 ID: Session 객체} 형태로 저장
        self._sessions: Dict[str, Session] = {}

    def _generate_session_id(self, length: int = 6) -> str:
        """Kahoot처럼 짧고 무작위적인 세션 ID를 생성합니다."""
        # 중복되지 않도록 확인하는 로직 추가 필요
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

    def create_session(self) -> Session:
        """새로운 게임 세션을 생성하고 반환합니다."""
        session_id = self._generate_session_id()
        # ID가 중복될 경우를 대비
        while session_id in self._sessions:
            session_id = self._generate_session_id()

        session = Session(session_id=session_id)
        self._sessions[session_id] = session
        print(f"새로운 세션 생성됨: ID = {session_id}")
        return session

    def get_session(self, session_id: str) -> Session | None:
        """세션 ID로 해당 세션 객체를 찾아 반환합니다."""
        return self._sessions.get(session_id)


# --- 사용 예시 ---
if __name__ == '__main__':
    # 1. 세션 관리자 생성
    manager = SessionManager()

    # 2. 새로운 세션(게임 방) 생성
    my_session = manager.create_session()

    # 3. 플레이어 추가
    player1 = my_session.add_player(name="Gemini")
    player2 = my_session.add_player(name="Bard")
    print(f"플레이어 입장: {[p.name for p in my_session.players]}")

    # 5. 게임 시작
    my_session.start_game()
    current_problem = my_session.get_current_problem()
    if current_problem:
        print(f"게임 시작! 첫 번째 문제: {current_problem.question} (정답: {current_problem.answer:.4f})")