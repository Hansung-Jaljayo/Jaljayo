# 말투 확장 문장(2026-10-17)의 정답 만드는 도우미
#
# 문장마다 정답 글자를 손으로 쓰면 칸 순서를 틀리기 쉬워서, 명령마다 함수를 두고 말한 값만 넘깁니다.
# 칸 순서와 이름은 ai/spec/spec.py의 SPEC을 그대로 따릅니다. 검사는 build_style_1017.py가 합니다.
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'spec'))
from spec import render

ROWS = []   # (문장, 정답, 갈래)
DROP = set()  # 겹침 검사로 뺀 문장. build_style_1017.py가 채운 뒤 문장 파일을 읽음


def G(out, text, group):
    """text의 줄마다 문장 하나. 빈 줄과 #으로 시작하는 줄은 건너뜁니다."""
    for line in text.strip('\n').split('\n'):
        q = line.strip()
        if q and not q.startswith('#') and q not in DROP:
            ROWS.append((q, out, group))


def _tt(time, rel=False):
    return 'none' if time == 'none' else ('relative' if rel else 'absolute')


def T(t='none', ta='none', td='none'):
    return [('target', t), ('target_ampm', ta), ('target_days', td)]


# 자세(maum_0)
def adj(part, d, amt='none', at=None):
    if at is None:
        at = 'none' if amt == 'none' else 'delta' if amt == 'small' else 'target' if amt in ('0', 'max') else 'delta'
    return render('maum_0', [('command', 'adjust'), ('part', part), ('direction', d), ('amount', amt), ('amount_type', at)])

def call(p): return render('maum_0', [('command', 'call'), ('purpose', p)])
def undo(): return render('maum_0', [('command', 'undo')])
def halt(): return render('maum_0', [('command', 'halt')])
def sd(p, c): return render('maum_0', [('command', 'set_default'), ('purpose', p), ('confirm', c)])

def res(p, date='none', ampm='none', time='none', rel=False):
    return render('maum_0', [('command', 'reserve'), ('purpose', p), ('date', date), ('ampm', ampm), ('time', time), ('time_type', _tt(time, rel))])

def chres(p, date='none', ampm='none', time='none', tt=None):
    return render('maum_0', [('command', 'change_reserve'), ('purpose', p), ('date', date), ('ampm', ampm), ('time', time), ('time_type', tt or _tt(time))])

def cres(p, c='no'): return render('maum_0', [('command', 'cancel_reserve'), ('purpose', p), ('confirm', c)])


# 알람(maum_1)
def aset(date='none', ampm='none', time='none', rel=False, typ='none', days='none', c='no'):
    rep = 'weekly' if days != 'none' else 'none'
    return render('maum_1', [('command', 'set'), ('date', date), ('ampm', ampm), ('time', time), ('time_type', _tt(time, rel)),
                             ('type', typ), ('repeat', rep), ('days', days), ('confirm', c)])

def ctime(t='none', ta='none', td='none', date='none', ampm='none', time='none', tt=None, scope=None):
    scope = scope or ('once' if date != 'none' else 'none')
    return render('maum_1', [('command', 'change_time')] + T(t, ta, td) + [('date', date), ('ampm', ampm), ('time', time),
                             ('time_type', tt or _tt(time)), ('scope', scope)])

def ctype(typ, t='none', ta='none', td='none', date='none', scope=None):
    scope = scope or ('once' if date != 'none' else 'none')
    return render('maum_1', [('command', 'change_type')] + T(t, ta, td) + [('date', date), ('type', typ), ('scope', scope)])

def clevel(level, t='none', ta='none', td='none'):
    return render('maum_1', [('command', 'change_level')] + T(t, ta, td) + [('level', level)])

def skip(date='none', t='none', ta='none', td='none', c='no'):
    return render('maum_1', [('command', 'skip')] + T(t, ta, td) + [('date', date), ('confirm', c)])

def dis(start='none', until='none', period='none', t='none', ta='none', td='none'):
    return render('maum_1', [('command', 'disable')] + T(t, ta, td) + [('start', start), ('until', until), ('period', period)])

def ena(create, date='none', t='none', ta='none', td='none'):
    return render('maum_1', [('command', 'enable')] + T(t, ta, td) + [('date', date), ('create', create)])

def dele(t='none', ta='none', td='none'):
    return render('maum_1', [('command', 'delete')] + T(t, ta, td))

def off(date='none', t='none', ta='none', td='none'):
    return render('maum_1', [('command', 'off')] + T(t, ta, td) + [('date', date)])

# 더 자기·미루기(2026-10-17 결정, snooze 없앰). 문장마다 둘 중 하나를 직접 고릅니다(낱말 규칙으로 가르지 않음)
# nap: 더 자겠다는 말, "다시 깨워", 맨말 "N분만 더" → 새 알람 제안(set, relative, confirm=yes).
#      보드가 "N분 뒤에 깨워 드릴까요?" 확인 뒤 만들고, 질문 알람 중이면 이번 회차만 미룸(최대 30분). 기존·다음 알람은 바꾸지 않음
# later: 알람을 미루라고 분명히 한 말 → 알람 시각 늦추기(change_time, later). 말한 시간은 30분이 넘어도 그대로 둠
def nap(t='none'): return aset(time=t, rel=True, c='yes')
def later(t='none'): return ctime(time=t, tt='later')


# 대답·그 밖
def ans(typ, v='none'): return render('maum_2', [('type', typ), ('value', v)])
def m3(r): return render('maum_3', [('reason', r)])
def m4(c): return render('maum_4', [('command', c)])
GC = render('General_Conversation', [])
