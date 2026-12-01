"""내 컴퓨터 전용: 로컬 실행에서 쓸 로그인 계정을 이 컴퓨터의 파일에 만든다. 실사이트 DB 는 건드리지 않는다.
자료를 따로 둘 때(LOCAL_SEPARATE_DATA=1 또는 DATABASE_URL 없음)만 필요하다. 같은 DB 를 쓸 때는 배포 사이트 계정으로 로그인한다.
비밀번호는 직접 입력하며 화면에 보이지 않는다. 같은 이름으로 다시 실행하면 비밀번호를 바꾼다."""
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
import os
from auth_v06 import Error, Store


def make(path, name, password):
    os.environ.pop('DAESATU_TEST_SCHEMA', None)
    store = Store(path)   # url 을 주지 않으면 이 컴퓨터의 SQLite 파일이다
    store.provision_manager(name, password)
    return store


if __name__ == '__main__':
    name = input('이름(한글 2~10자): ').strip()
    password = getpass.getpass('새 비밀번호(8자 이상, 화면에 안 보여요): ')
    if password != getpass.getpass('한 번 더: '):
        raise SystemExit('두 비밀번호가 달라요.')
    try:
        make(ROOT / '.runtime' / 'accounts.sqlite3', name, password)
    except Error as e:
        raise SystemExit(str(e))
    print('만들었어요. 로컬 화면에서 이 이름과 비밀번호로 로그인하세요.')
