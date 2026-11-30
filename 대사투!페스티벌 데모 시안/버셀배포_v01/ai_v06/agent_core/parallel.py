"""서로 기다릴 필요가 없는 일을 동시에 돌린다. 결과는 넣은 순서대로 돌려준다."""
from concurrent.futures import ThreadPoolExecutor

MAX_WORKERS = 4


def run_all(functions):
    """[함수] → [(성공 여부, 결과 또는 예외)]. 하나가 실패해도 나머지는 끝까지 돌린다."""
    def guard(fn):
        try:
            return True, fn()
        except Exception as e:
            return False, e

    if len(functions) <= 1:
        return [guard(f) for f in functions]
    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(functions))) as pool:
        return list(pool.map(guard, functions))
