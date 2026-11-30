"""AI 가 암산하지 않게 하는 작은 도구: 계산과 날짜·요일. 코드는 실행하지 않는다."""
import ast
import datetime
import operator

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
WEEKDAYS = '월화수목금토일'
LIMIT = 10 ** 15


def calculate(expression: str) -> str:
    """사칙연산과 괄호만 계산한다."""
    text = str(expression or '').replace(',', '').replace('×', '*').strip()
    if not 0 < len(text) <= 200:
        return '계산식을 1~200자로 주세요.'

    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            result = _OPS[type(node.op)](value(node.left), value(node.right))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            result = -value(node.operand)
        else:
            raise ValueError('숫자와 + - * / ( ) 만 쓸 수 있습니다.')
        if abs(result) > LIMIT:
            raise ValueError('너무 큰 수입니다.')
        return result

    try:
        out = value(ast.parse(text, mode='eval').body)
    except ZeroDivisionError:
        return '0으로 나눌 수 없습니다.'
    except (SyntaxError, ValueError, RecursionError) as e:
        return '계산할 수 없습니다: %s' % (e if isinstance(e, ValueError) else '식의 형식을 확인해 주세요.')
    if isinstance(out, float) and out.is_integer():
        out = int(out)
    return '%s = %s' % (expression, format(out, ',') if isinstance(out, int) else round(out, 4))


def check_date(date: str, until: str = '') -> str:
    """YYYY-MM-DD 의 요일. until 을 주면 두 날짜 사이의 일수(양끝 포함)도 알려 준다."""
    try:
        start = datetime.date.fromisoformat(str(date).strip())
        end = datetime.date.fromisoformat(str(until).strip()) if str(until).strip() else None
    except ValueError:
        return '날짜는 YYYY-MM-DD 로 주세요. 없는 날짜는 확인할 수 없습니다.'
    out = '%s는 %s요일' % (start.isoformat(), WEEKDAYS[start.weekday()])
    if end:
        if end < start:
            return '끝 날짜가 시작 날짜보다 앞입니다.'
        out += ', %s는 %s요일, 두 날짜를 포함해 %d일' % (end.isoformat(), WEEKDAYS[end.weekday()], (end - start).days + 1)
    return out + '입니다.'


FUNCS = {'calculate': calculate, 'check_date': check_date}
SPECS = {
    'calculate': {'name': 'calculate', 'description': '합계·곱셈·비교를 계산한다. 숫자와 + - * / ( ) 만 쓴다. 예: 200000000+150000000',
                  'parameters': {'type': 'object', 'required': ['expression'], 'properties': {'expression': {'type': 'string'}}}},
    'check_date': {'name': 'check_date', 'description': '날짜의 요일을 확인한다. until 을 주면 기간 일수도 알려 준다.',
                   'parameters': {'type': 'object', 'required': ['date'], 'properties': {
                       'date': {'type': 'string', 'description': 'YYYY-MM-DD'}, 'until': {'type': 'string', 'description': 'YYYY-MM-DD (선택)'}}}},
}
