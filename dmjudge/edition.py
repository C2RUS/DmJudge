"""어떤 판인지: indicator.py(게임 위에 띄우는 창)가 들어 있으면 일반판, 없으면 OBS판. obs_server.py까지 없으면 클린판. practice.py까지 있으면 개인용.

OBS판에는 게임 화면 위에 창을 띄우는 코드 자체가 없다. 인디케이터는 OBS 브라우저 소스로만 볼 수 있다.
클린판에는 치는 동안 보여 주는 것이 아예 없다 (인디케이터도 OBS 인디케이터도 없고, 창의 FAST/SLOW 개수도 곡이 끝난 뒤에 나온다).
"""
import functools
import os


@functools.lru_cache(maxsize=None)            # 켜져 있는 동안 안 바뀜 (그릴 때마다 파일을 찾아보지 않게)
def _has(f):
    return os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), f))


def is_obs():
    """게임 위에 띄우는 창이 없는 판 (OBS판과 클린판)"""
    return not _has("indicator.py")


def is_clean():
    return is_obs() and not _has("obs_server.py")


def is_personal():
    return _has("practice.py")


def name():
    return "개인용" if is_personal() else "클린판" if is_clean() else "OBS판" if is_obs() else "일반판"
