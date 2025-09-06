import random
from models import Operator, Number, Problem


# --- 문제 생성 로직 ---

class RandomInt:
    """템플릿 내에서 사용할 무작위 정수 생성기"""

    def __init__(self, a: int, b: int):
        self.a = a
        self.b = b

    def get(self) -> int:
        return random.randint(self.a, self.b)


class RandomFloat:
    """템플릿 내에서 사용할 무작위 실수 생성기"""

    def __init__(self, a: float, b: float, digits: int = 2):
        self.a = a
        self.b = b
        self.digits = digits

    def get(self) -> float:
        return round(random.uniform(self.a, self.b), self.digits)


# --- 문제 템플릿 ---
templates = [
    ["sqrt", "(", RandomInt(1, 10000), ")"],
    ["e^", "(", RandomInt(1, 10), ")"],
    ["ln", "(", RandomInt(10, 10000), ")"],
    ["log10", "(", RandomInt(10, 10000), ")"],
    ["e^", "(", "sqrt", "(", RandomInt(2, 50), ")", ")"],
    ["e^", "(", "e^", "(", RandomFloat(0.1, 2.0, 1), ")", ")"],
    ["e^", "(", "sqrt", "(", "sqrt", "(", "e^", "(", RandomFloat(0.1, 1000.0, 1), ")", ")", ")", ")"],
    [RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000)],
    # [RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000), "+", RandomInt(1, 1000)],

]


def generate_expression():
    """템플릿 중 하나를 무작위로 선택하여 수식 리스트를 생성합니다."""
    template = random.choice(templates)
    expression = []
    for part in template:
        if isinstance(part, (RandomInt, RandomFloat)):
            expression.append(Number(part.get()))
        elif isinstance(part, str):
            expression.append(Operator(part))
        elif isinstance(part, Number):
            expression.append(part)
        elif isinstance(part, (int, float)):
            expression.append(Number(part))
    return expression


def create_problem() -> Problem:
    """무작위 수식을 생성하여 Problem 객체를 반환합니다."""
    expression = generate_expression()
    return Problem(expression)