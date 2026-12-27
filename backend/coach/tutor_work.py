"""Shared data and elementary row operations for small exact tutoring tasks."""

from dataclasses import dataclass, field

import sympy as sp

from .tutor_fit_inputs import FIT, TRIALS


def tex(value):
    if isinstance(value, sp.MatrixBase):
        return (
            r'\begin{pmatrix}'
            + r'\\'.join('&'.join(sp.latex(x) for x in row) for row in value.tolist())
            + r'\end{pmatrix}'
        )
    return sp.latex(value)


@dataclass(frozen=True)
class Work:
    operation: str
    title: str
    source: str
    answer: str
    reason: str
    steps: tuple[str, ...] = ()
    carried: bool = False
    details: tuple[tuple[str, str], ...] = ()
    coefficients: tuple[str, ...] = ()
    reverse: bool = False
    targets: tuple[str, ...] = ()
    issue: bool = False
    comparison: tuple[tuple[str, str], ...] = ()
    eigen_check: dict | None = field(default=None, repr=False, compare=False)
    vector_task: bool = False
    fit_check: dict | None = field(default=None, repr=False, compare=False)
    residual_sign: int = 0
    qr: dict | None = field(default=None, repr=False, compare=False)
    qr_data: dict | None = field(default=None, repr=False, compare=False)
    qr_trial: dict | None = field(default=None, repr=False, compare=False)
    equation_trial: dict | None = field(default=None, repr=False, compare=False)
    partial_trial: dict | None = field(default=None, repr=False, compare=False)

    def note(self):
        two = self.operation in ('product', 'combination')
        context = ('沿用上一问的矩阵 A 和 B。' if two else '沿用上一问的原矩阵。') if self.carried else ''
        if self.carried and self.operation in ('system','check_system','partial_system'):
            context = '沿用上一问的方程组。'
        if self.carried and self.operation in FIT:
            context = '沿用上一问的 A 和 b。'
        if self.carried and self.vector_task:
            context = '沿用上一问的向量。'
        if self.carried and len(context + self.source + self.answer + self.reason) <= 350:
            context += r'\[' + self.source + r'\]'
        return {
            'state': 'issue' if self.issue else ('pending' if self.partial_trial else 'ok'),
            'line': 0,
            'title': self.title,
            'detail': context + r'\[' + self.answer + r'\]' + self.reason,
        }

    def reference(self):
        data = {
            '项目': self.title,
            '按此计算': self.source,
            '结果': self.answer,
            '复核': self.reason,
            '步骤': list(self.steps),
            '沿用上一问': self.carried,
        }
        if self.eigen_check:
            data['特征值核对'] = self.eigen_check
        if self.operation in FIT:
            data['最小二乘核对'] = {
                '请求': self.operation,
                '提示': '区分 Ax=b 和正规方程。系数为 x，投影 p=Ax，残差 r=b−p。Aᵀr=0 不代表 r=0。列相关时保留自由参数，不假设正规矩阵可逆。'
            }
            if self.operation in TRIALS:
                data['最小二乘核对'].update({
                    '提示': '先检验投影点在 A 的列空间内，再验证残差与每一列正交。Aᵀr=0 不代表 r=0。',
                    '学生候选': '只核验这一组候选。以复核结论为准，不把最小二乘解与精确解混为一谈。'
                    '残差可按两种相反方向定义，保留学生明示的减法方向。不要替学生换一组答案。',
                    '需要调整': self.issue,
                })
            fit = data['最小二乘核对']
            fit['方向来源'] = {
                1: '学生明示 r=b−Ax。',
                -1: '学生明示 r=Ax−b。',
                0: '学生未指定方向。若写残差，请说明本次采用的定义，不能说是学生写的约定。',
            }[self.residual_sign]
            if self.fit_check:
                from .normal_review import Normal
                proof = Normal.build(self.fit_check['矩阵'], self.fit_check['右端']).facts()
                fit['正规方程复算'] = proof
                if '投影' in self.fit_check:
                    fit['已验数据'] = self.fit_check
                    fit['说明'] = '正向残差是本站以 b−Ax 复算的数值。系数不唯一时，其他产生同一投影的系数也成立。'
                else:
                    fit['题设'] = self.fit_check
        if self.qr:
            data['正交化复算'] = {
                '请求': self.operation, '矩阵名': self.source.partition('=')[0], **(self.qr_data or {}),
                '秩': self.qr['rank'], '无新方向的列': self.qr['skipped'],
                '说明': '先复核原列关系。余量是零只说明没有新方向，原列未必相等。严格区分相等和成倍。'
                        '按原始列顺序，先减投影再单位化，零向量不单位化。U 的列是正交方向，Q 的列才是单位方向。'
                        '紧凑 QR 只取秩个正交单位列。正交基可逐列乘非零常数，标准正交基须保持单位长度。'
                        'Q 的列变号时 R 的对应行也要变号。检验 QᵀQ=I 和 QR 等于原矩阵，不凭外观下结论。',
            }
        if self.qr_trial:
            data['学生的QR分解'] = {
                'Q': self.qr_trial['q'], 'R': self.qr_trial['r'], '通过': not self.issue,
                '说明': '核验给出的 Q 和 R。先看维数、正交归一、上三角结构，再看乘积是否还原原矩阵。'
                        '只解释已核对的条件，指出第一处不满足的条件。不要擅自要求正对角元或唯一解。',
            }
        if self.equation_trial:
            data['方程组代回'] = {
                '代入值': self.equation_trial['values'], '逐行成立': self.equation_trial['matches'],
                '唯一': self.equation_trial['unique'], '核对目标': self.equation_trial['claim'],
                '说明': '逐行核对整理成 Ax=b 后的等式。false 表示这一行代入不成立。'
                        '候选不满足方程组不能推出方程组无解。满足全部方程不能直接推出是唯一解。'
                        '没有书写推导不算错误，不能猜测学生使用了哪一步消元。',
            }
            if inline := self.equation_trial.get('inline'):
                group = data['方程组代回']
                group['回代核对'] = inline
                group['说明'] += ('区分最后的数值和回代推理。equality 表示原稿中的等号不成立，'
                                'deduction 表示推论缺少条件，consistent 只说明逐个等号代入相符。'
                                '分别说明原方程和原稿是否成立，引用具体错式或缺少的条件，不能笼统判为全对或全错。')
        if self.partial_trial:
            p = self.partial_trial
            data['部分取值核对'] = {
                '学生代入': p['values'], '还没填': p['missing'], '能否补全': p['feasible'],
                '原题本身无解': p['inconsistent'], '产生矛盾的式号': p['conflict'],
                '在原题全部解中固定': p['forced'], '可随原题整组解改变': p['variable'],
                '原题自由度': p['originalFree'], '给定这些值后剩余自由度': p['remaining'],
                '说明': '只核对学生写出的取值能否补全。可补全不等于已经答完，选定后唯一能补全不代表原题唯一。'
                        '不猜空白为零，不编造推导。给出一个下一步提示，不替学生填其余未知数。'
                        '若原题有解但代入后冲突，不能说原题无解，也不要把矛盾归咎于其中一个变量。',
            }
        if self.partial_trial or self.equation_trial or self.qr_trial or self.qr or self.vector_task or self.operation in FIT:
            data['步骤说明'] = [caption for caption, _ in self.details]
        if self.coefficients:
            data['多项式核对'] = {
                '矩阵名': self.source.partition('=')[0],
                '矩阵在前': self.reverse,
                '降幂系数': list(self.coefficients),
                '步骤说明': [caption for caption, _ in self.details],
            }
        return data


def affine_solution(a, b, r, pivots):
    """Read all solutions from the RREF of [A|b] and check the entire family."""
    free = [j for j in range(a.cols) if j not in pivots]
    result = sp.zeros(a.cols, 1)
    for i, j in enumerate(free, 1):
        result[j] = sp.Symbol(f't_{i}', real=True)
    for i, j in enumerate(pivots):
        result[j] = r[i, -1] - sum((r[i, k] * result[k] for k in free), sp.Integer(0))
    if a.rank() != len(pivots) or any(sp.expand(t) != 0 for t in a * result - b):
        raise ValueError('inconsistent reduced system')
    return result, free


def reduce_rows(matrix, columns, record=None):
    """Return RREF, pivot positions and elementary operations on the entire row."""
    r = matrix.copy()
    pivots, actions = [], []
    if record:
        record(r, '', '', ())
    for j in range(columns):
        top = len(pivots)
        k = next((i for i in range(top, r.rows) if r[i, j]), None)
        if k is None:
            continue
        if k != top:
            r.row_swap(k, top)
            actions.append(rf'R_{top + 1}\leftrightarrow R_{k + 1}')
            if record:
                record(r, actions[-1], f'交换第 {top + 1} 行与第 {k + 1} 行，选取非零主元。', (top, k))
        scale = r[top, j]
        if scale != 1:
            r[top, :] = r[top, :] / scale
            actions.append(rf'R_{top + 1}\leftarrow {tex(1 / scale)}R_{top + 1}')
            if record:
                record(r, actions[-1], f'第 {top + 1} 行每个数都除以 {scale}，让主元变成 1。', (top,))
        for i in range(r.rows):
            factor = r[i, j]
            if i == top or not factor:
                continue
            r[i, :] = r[i, :] - factor * r[top, :]
            sign = '-' if factor > 0 else '+'
            multiple = '' if abs(factor) == 1 else tex(abs(factor))
            actions.append(rf'R_{i + 1}\leftarrow R_{i + 1}{sign}{multiple}R_{top + 1}')
            if record:
                record(
                    r, actions[-1], f'用第 {top + 1} 行把第 {i + 1} 行第 {j + 1} 列的 {factor} 消成 0。', (i,)
                )
        pivots.append(j)
    return r, tuple(pivots), tuple(actions)
