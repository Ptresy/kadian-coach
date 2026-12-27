"""One step of help. Do not return worked results, answer keys or model text."""

import re

from .tutor_inputs import read_task
from .tutor_math import checked
from .engine import diagnose, normalize
from .process_coach import explain


def hint(title, action, prompt, *, line=0):
    return {'kind':'hint','title':title,'action':action,'prompt':prompt,'line':line}


def _expand(a, *, second_order=False):
    if not a:
        return _METHOD['det']
    if len(a)==1:
        return ('回到一阶定义','先确认矩阵只有一行一列。','一阶行列式是否还需要做交叉相乘？')
    if len(a)==2 and second_order:
        return ('先把两条对角线分开', '指着左上角和右下角，写出第一个乘积。再单独写出另一个乘积，先别算差。',
                '两个乘积之间是什么符号？遇到负数，括号有没有保留？')
    i=min(range(len(a)),key=lambda i:sum(bool(v) for v in a[i]))
    return ('先选一行展开',f'试着沿第 {i+1} 行展开。圈出非零项，给每项标出所在行号和列号。',
            '每一项的正负号怎样由行号与列号之和决定？')


# Each entry suggests a single operation and a way to check it. Never use
# a private target value, a generated solution, or a topic's worked example.
_METHOD = {
    'det':('拆开行列式','先找含零最多的行或列，给每个需要展开的元素标上位置。','划掉所在行和列后，余下的方阵是几阶？'),
    'product':('先算一个位置','只写结果左上角。把左矩阵第一行和右矩阵第一列按顺序配对，先列乘积。','两边的元素个数相同吗？相乘之后还要做什么？'),
    'row':('先圈出目标行','只在箭头左边那一行操作。按题目给的倍数先处理第一列，保留其他行。','同一行的每个元素都做了相同的操作吗？'),
    'assumption':('检查使用前提','把已知的矩阵性质和可逆所需的条件分别写下来，试着找一个满足已知的简单矩阵。','那个矩阵的行或列有没有可能线性相关？'),
    'rank':('找第一个主元','从左边开始，找到第一个含非零数的列，选一个非零元素作为主元。','把它下方同列的数消成零时，整行都跟着算了吗？'),
    'det_rows':('逐次跟踪变化','先把第一次交换两行写成一个独立操作，只记录它对行列式符号的影响。','第二个操作改变一行还是所有行？应该怎样记它的倍数？'),
    'det_scale':('区分整矩阵与单行倍乘','把乘在矩阵外面的数写到每一行前面，数一数能从几行分别提取因子。','提完因子后，原上三角矩阵的行列式可以怎样快速求？'),
    'det_inverse_product':('先分开两个因子','把逆矩阵与另一矩阵的乘积取行列式，先用乘法性质拆开。','从逆矩阵与原矩阵相乘得到单位矩阵，能推出两个行列式的什么关系？'),
    'system':('把方程排齐','按同一未知数顺序排列每一行，把常数放到右边，缺的系数补零。','消去第一个未知数时，右侧常数也做了同样操作吗？'),
    'system_particular':('先分清哪些量可以选','把常数列拼到系数矩阵右边。化成阶梯形后标出主元列。','哪一列没有主元？给对应变量选一个值以后，该从哪一行回代？'),
    'system_inconsistent':('左右两部分一起消元','把常数列拼到系数矩阵右边，对整个增广矩阵做相同的行变换。','最后一列有没有单独产生主元？两个秩要按什么顺序填？'),
    'system_overdetermined':('保留全部方程','先选一个主元，把它下方同列的数都消去，保留第三行和常数列。','最后一行还能不能提供新的约束？'),
    'null_vector':('先找可自由选的量','化简系数矩阵，标出自由变量。先让其中一个自由变量取非零值。','回代后每一行都为零吗？你写出的向量本身是否非零？'),
    'null_basis':('每次只改变一个自由变量','先给自由变量编号，选其中一个取非零值，其余取零，再回代求一列。','还缺几列才能覆盖所有自由方向？'),
    'null_dimension':('从主元数开始','对矩阵做行消元，只数系数部分的主元。','未知数总数减去主元个数，数到的是哪一类变量？'),
    'combination':('把未知系数排成一列','保持题目给的列顺序。只看各列第一项，写出第一个坐标的等式。','同一列在不同坐标的等式中用的是同一个系数吗？'),
    'combination_redundant':('允许不同的表示','把目标向量拼到生成向量右侧做消元，先标出哪些系数可以自由选。','题目是要一组系数，还是要列出所有表示？'),
    'combination_reconstruct':('按列加权','把第一个系数乘到整个第一列上，先写下这一列的贡献。','其他系数分别对应哪一列？向量相加要对齐哪些位置？'),
    'dependence_relation':('从系数入手','为每一列配一个系数，令加权和等于零向量，先写第一个坐标对应的方程。','能否让至少一个系数非零，再解其余系数？'),
    'column_basis':('记下主元在哪些列','给原矩阵的列编号，行消元后只抄下主元所在的列号。','按这些编号选基向量时，应该回到原矩阵还是使用化简后的列？'),
    'basis_coordinates':('保持基的顺序','把基向量按题目顺序排成矩阵，用未知坐标作为系数。先写第一行的等式。','各系数乘回对应基向量再相加，能还原给定向量吗？'),
    'basis_dimension':('从生成集里找独立方向','把生成向量排成列并开始消元，记录主元位置。','列的总数和独立方向的个数一定一样吗？'),
    'inner_product':('对齐相同位置','先写两个向量第一对对应分量的乘积，保留负号和括号。','把所有位置的乘积相加后，怎样据此判断是否正交？'),
    'projection_line':('先定投影方向','把投影写成给定方向向量的一个未知倍数，先别求这个倍数。','原向量减去投影后，与方向向量的内积应该满足什么条件？'),
    'projection_plane':('把投影写成列组合','用未知系数表示投影点，写下原向量减去投影的差。','这个差向量是否需要与每一列都垂直？'),
    'least_squares':('从残差建立方程','先写出残差。把它和系数矩阵的第一列做内积，利用垂直条件。','其他列是否也要满足同样的条件？题目要的是系数还是投影点？'),
    'spectrum_triangular':('利用三角结构','写出特征矩阵，先看它是否仍保持三角形。','如果同一个因子出现多次，特征值要记几次？'),
    'spectrum_symmetric':('写出特征矩阵','引入一个未知数，从对角位置开始写特征矩阵，保留非对角项的符号。','展开二阶行列式时，两个非对角元素怎样参与？'),
    'spectrum_repeated':('保留因子次数','将特征多项式分解成因子，先在每个因子旁标注次数。','按重数统计的总数是否和矩阵阶数相同？'),
    'characteristic_coefficients':('确认行列式顺序','按题目的顺序构造特征矩阵，检查未知数和原对角元谁在前。','多项式按降幂排列时，缺项要怎样占位？'),
    'eigenvector':('把特征向量问题改写为齐次方程','从矩阵的每个对角元减去给定的特征值，非对角元先保持不变。','得到的齐次方程里，怎样选取自由变量才能避开零向量？'),
    'eigenbasis_repeated':('检查整个特征空间','先对减去特征值倍单位矩阵后的系数矩阵做行消元，标出所有自由变量。','要给出完整一组基，只有一个方向的倍数够吗？'),
    'diagonalization':('按列寻找特征向量','先求一个特征值对应的非零特征向量，把它作为候选矩阵的第一列。','继续选列时，怎样同时保证每列都是特征向量且所有列线性无关？'),
    'diagonalize_repeated':('单独核对重根','先写重根对应的齐次方程，数出独立的自由方向。','重根出现的次数能直接替代独立特征向量的个数吗？'),
    'defective_dimension':('先看特征空间维数','对给定特征值写出特征方程对应的齐次线性方程组，开始消元。','自由变量个数与代数重数有什么区别？'),
    'quadratic_matrix':('先放平方项','把每个平方项的系数填到对称矩阵相应的对角位置。','展开时，一个交叉项会从哪两个互为对称的位置得到贡献？'),
    'quadratic_congruence':('先处理转置','把给出的换元代入二次型，暂时不要乘开，先处理左侧向量的转置。','两个矩阵相乘后再转置，顺序有什么变化？'),
    'quadratic_value':('先做矩阵乘列向量','把给定向量放在矩阵右侧，先计算乘积的第一项。','最后把哪个行向量放到左侧，才能得到标量？'),
    'leading_minors':('从左上角取子矩阵','在原矩阵上圈出前一行一列、前两行两列对应的方块。','每个方块取行列式后，要按什么顺序填写？'),
    'inertia':('保留正、负和零三类','先按实对称矩阵的结构选择求特征值或合同化简的方法，再按符号分组。','三类的个数加起来，与原矩阵阶数一致吗？'),
    'positive_flag':('逐阶检查顺序主子式','先检查左上角的一阶子式，再向右下角扩大一阶。','所有顺序主子式都需要满足什么符号条件，才能判断正定？'),
}


_KEYS = {
    'det_sparse':'det', 'independence_det':'det', 'system_unique':'system',
    'combination_plane':'combination', 'combination_space':'combination',
    'null_vector_plane':'null_vector', 'null_vector_space':'null_vector',
    'independence_rank':'rank', 'dependence_basis':'null_basis',
    'basis_columns':'column_basis', 'basis_kernel':'null_basis',
    'eigenvector_triangular':'eigenvector', 'eigenvector_symmetric':'eigenvector',
    'eigenvector_defective':'eigenvector', 'diagonalize_distinct':'diagonalization',
    'diagonalize_symmetric':'diagonalization', 'quadratic_matrix2':'quadratic_matrix',
    'quadratic_matrix3':'quadratic_matrix', 'inertia_semidefinite':'inertia',
    'inertia_indefinite':'inertia',
}


def _rank(a):
    if not any(x for row in a for x in row):
        return ('先检查每一行','逐行看有没有非零元素，再想想主元需要满足什么条件。','没有非零行时，能得到几个主元？')
    return _METHOD['rank']


_RECHECK = {
    'substitution':('先把已知的分量代回你写的其他式子。每次只看一个等号，再核对原题的每一行。','这组数满足全部方程吗？如果还声称唯一，主元的个数够吗？'),
    'sign':('先不要重写两个乘积，只看连接它们的符号。','主对角线与副对角线对应的排列，符号相同吗？'),
    'order':('给左右矩阵分别标记行数和列数，再回到题目核对书写顺序。','交换两个因子后，左上角还是原先两组数的内积吗？'),
    'arithmetic':('保留展开方式，分别计算两个乘积，再核对它们之间的运算。','负数外的括号在最后一步怎样去掉？'),
    'equality':('暂时遮住最后的结果，从左到右，每次只复算等号两边的数。','第一个两边不相等的等号在哪里？'),
    'zero_vector':('回到齐次方程，看看自由变量能否换一种取值。','题目需要任意解，还是非零的方向？'),
}


def exercise_hint(exercise, steps):
    code = exercise.get('_check',{}).get('task',exercise['kind'])
    key = _KEYS.get(code,code)
    if key not in _METHOD:
        return {'kind':'unsupported'}
    method = _METHOD[key]
    if key == 'det':
        method = _expand(exercise['matrices'].get('A'),second_order=True)
    elif key == 'rank':
        method = _rank(exercise['matrices']['A'])
    title, action, prompt = method
    if not steps:
        return hint(*method)
    # Reuse the same deterministic draft check, but keep the calculation
    # and the final verdict out of the hint. Do not quote the student's text.
    result = explain(exercise, diagnose(exercise,steps))
    coach = result['coach']
    if (i := result['first_issue']) is not None:
        line = i + 1
        if result['status'] == 'needs_revision':
            if coach['kind'] in _RECHECK:
                action, prompt = _RECHECK[coach['kind']]
            elif re.fullmatch(r'[\d.+*/()^=\s-]+', normalize(steps[i])) and '=' in normalize(steps[i]):
                action, prompt = _RECHECK['equality']
            return hint(f'先回看第 {line} 步', action, prompt, line=line)
        return hint(f'先确认第 {line} 步的写法',
                    '这行还没读准。把最关键的等式单独写一行，保留负号和括号。',
                    '这一步是你选定的值、中间关系，还是最后要交的结果？',line=line)
    if result['goal_reached'] and coach['process'] in ('supported','result_only'):
        return hint('在原题上自检','遮住你的结论，换个顺序核对使用过的条件。',prompt)
    last = result['steps'][-1]
    if last.get('choice_check'):
        return hint('沿用刚才的取值','把已选的量代回一个含其他未知数的方程。先写出剩余变量间的关系。',
                    '其他方程也都能同时满足吗？')
    if last.get('linear_equation') or last.get('normal_equation'):
        return hint('沿用已列的等式','对齐已写出的等式，找一个还没消去的未知数。先核对约束是否够用。',
                    '下一行能否从原方程推出，而不增加额外限制？')
    return hint(title,action,prompt)


_FREE = {
    'inverse':('从单位矩阵开始','先检查矩阵是不是方阵。若为方阵，把同阶单位矩阵接在右边。','每次行变换有没有同时作用于左右两部分？'),
    'transpose':('只处理第一行','把原矩阵的第一行从左到右读出，按这个顺序放到新矩阵的第一列。','换位之后行数和列数怎样变化？'),
    'trace':('定位主对角线','先检查是否为方阵，再标出行号与列号相同的位置。','求迹时，这些位置是相加还是相乘？'),
    'combination':('先核对尺寸','对齐两个矩阵的行和列，保留各自前面的系数与正负号。','左上角的两个数分别要乘什么，再怎样合并？'),
    'orthogonalize':('从第一个方向开始','按原来的列顺序找一个非零方向，先保留它，其他列依次减去在已有方向上的投影。','扣掉投影后如果得到零向量，能直接拿它做单位化吗？'),
    'check_qr':('先查 Q 的列','先算第一列与自身的内积，再考虑它与其他列是否正交。','换符号时，R 的对应位置能一起配合，使乘积仍还原原矩阵吗？'),
    'candidate':('先看向量能否作为候选','先排除零向量。只取原矩阵的一行与向量相乘，先不展开整道题。','对应分量为零时，怎样避开除以零来比较？'),
    'characteristic':('先确定多项式的约定','看题目把变量倍的单位矩阵放在哪一边，再逐格写出特征矩阵。','换序会让每行多出什么因子？矩阵的阶数会影响符号吗？'),
    'cosine':('先检查长度','确认两个向量都非零，写出各自的长度与它们的内积，先不求角。','内积除以两个长度的乘积之后，结果应落在哪个范围？'),
    'norm':('先求长度的平方','把每个分量分别平方，再把这些平方相加。','题目要的是长度，还是长度的平方？'),
    'unit':('先确认向量非零','先计算各分量的平方和，检查向量能否单位化。','怎样在不改变方向的前提下让长度变成一个单位？'),
    'distance':('从差向量开始','先把两个向量同一位置的分量相减，写成一个新向量。','接下来应求差向量的什么量？'),
    'component':('明确投影的方向','先检查方向向量非零，再把它单位化。','题目要带正负号的分量、非负长度还是投影向量？'),
    'check_projection':('分开核对两个条件','先看你写的点是否在列空间，再检查原向量与它的差。','这个差向量应该与哪些方向正交？'),
    'check_x':('先算一个分量','先用系数矩阵第一行与你写的系数相乘，再和常数列第一项比较。','精确解要检查残差为零，最小二乘解又要检查什么？'),
    'check_fit':('先写出残差','用你给出的系数计算残差，找出矩阵的第一列。','残差和每一列是否正交？残差本身必须为零吗？'),
    'check_residual':('对齐残差的方向','确认你用的是观测值减拟合值，还是反过来。先用这个约定还原投影点。','投影点是否在列空间里？残差与每一列正交吗？'),
}

_ALIASES = {
    'square':'product','cube':'product',
    'orthonormal':'orthogonalize','qr':'orthogonalize','qr_q':'orthogonalize','qr_r':'orthogonalize',
    'spectrum':'characteristic','eigenvectors':'characteristic','characteristic_equation':'characteristic',
    'eigenspace':'eigenvector','diagonalize':'diagonalization',
    'angle':'cosine','projection_length':'component','inner':'inner_product','orthogonal':'inner_product',
    'fit_residual':'least_squares','fit_distance':'least_squares','normal':'least_squares',
    'column_projection':'projection_plane','check_exact':'check_x',
}


def _system_task(task):
    if task.operation=='system':
        for j,name in enumerate(task.names):
            rows = [i+1 for i,n in enumerate(task.a[:,j]) if n]
            if len(rows)>=2:
                return hint('先消一个未知数',
                            f'把第 {rows[0]} 式和第 {rows[1]} 式中的 '+name.replace('_','')+' 移到左边，比较它的两个系数。',
                            '哪一式要乘一个倍数？相加还是相减，才能消掉这一项？')
        return hint(*_METHOD['system'])
    work=checked(task)
    if not work:
        return {'kind':'unsupported'}
    if p:=work.partial_trial:
        if not p['feasible']:
            ids = '、'.join(str(i) for i in p['conflict'])
            stage = '先不代入你的值，对照原题' if p['inconsistent'] else '只代入已经填的量，检查'
            return hint('对照相关方程',stage+f'第 {ids} 式，尝试消去剩余的未知数。',
                        '左边全部消去时，右边也能同时消去吗？')
        unknown = p['missing']
        for i,row in enumerate(task.a.tolist(),1):
            present=[name for name,n in zip(task.names,row) if n]
            targets=[name for name in present if name in unknown]
            if targets:
                target=targets[0].replace('_','')
                return hint('沿用你选定的值',
                            f'回到第 {i} 式，把已知项移到右边。先整理含 '+target+' 的项，保留它前面的系数。',
                            '这一步用到了哪一条等式？其他行也能同时满足吗？')
        return hint('看看剩余变量出现在哪里','逐列检查，哪些未知数在每个方程里系数都为零？',
                    '改变这样的分量，会改变任意一行的结果吗？')
    if inline := work.equation_trial.get('inline'):
        if inline['state']=='equality':
            i=next(i for i,row in enumerate(inline['rows'],1) if not row['equal'])
            return hint(f'先看你写的第 {i} 个式子','把你算出的数代回这一小段，按从左到右的顺序逐个比较等号两侧。',
                        '即使最后的数能代回原方程，每个中间等号也都成立吗？')
        if inline['state']=='deduction':
            return hint('区分选择和推论',f"回到你写的第 {inline['index']} 个式子。只保留前面的条件，试试能不能换一个取值。",
                        '这一步是前面必然推出的，还是为了构造一组解而选的？')
    rows=work.equation_trial['matches']
    if not all(rows):
        i=rows.index(False)+1
        return hint(f'先检查第 {i} 式',f'只把你写的各个数代回第 {i} 式，分开计算左右两边。',
                    '每个变量和系数都对齐了吗？负数有没有连同括号一起代入？')
    return hint('再检查解的范围','把已代回的这组值放在一旁，观察系数矩阵有没有自由列。',
                '找到一个满足条件的点，是否就能说明找到了全部解？')


def free_hint(question, previous):
    trail = previous if isinstance(previous,list) else [previous] if previous else []
    # Remove only a closed list of requests about presentation. Do not strip
    # an extra mathematical condition to make an unsupported question fit.
    pattern=r'(?:只给(?:我)?(?:下一步|提示|一点提示)|给个提示|先别说答案|不要直接给答案)'
    text=re.sub('^'+pattern+r'[\s，,。:：]+','',question.strip())
    text=re.sub(r'[\s，,。:：]+'+pattern+r'[。！!？?]*$','',text)
    task=read_task(text,trail)
    if not task:
        return {'kind':'unsupported'}
    op=task.operation
    if op in ('system','check_system','partial_system'):
        return _system_task(task)
    if op=='det':
        if task.a.rows!=task.a.cols:
            return hint('先核对阶数','数一数矩阵的行和列。','行列式对矩阵形状有什么要求？')
        return hint(*_expand(task.a.tolist(),second_order=True))
    if op in ('rank','rref'):
        return hint(*_rank(task.a.tolist()))
    if op=='nullspace':
        return hint('先看主元位置','化成阶梯形，找出有没有不含主元的列。','每列都有主元时，齐次方程还能取到非零向量吗？')
    if op in ('product','square','cube'):
        right = task.b if op=='product' else task.a
        if right is None or task.a.cols != right.rows:
            return hint('先核对乘法的维度','写出两个因子的行数和列数，把相邻的两个维度圈出来。','左边一行的元素能和右边一列逐个配对吗？')
    if op=='projection':
        return hint('先标出目标方向','确认向量投向谁，查看目标方向是否为零向量。若非零，用它的一个未知倍数表示投影。',
                    '原向量减去投影后，应该与哪个方向垂直？')
    if op in ('ata','aat'):
        return hint('先理清转置位置','把转置后的维度写在对应矩阵旁边，按照题目的顺序排列两个因子。',
                    '内侧的维度能对齐吗？乘积的行数和列数分别由谁决定？')
    key = _ALIASES.get(op,op)
    method = _FREE.get(key) or _METHOD.get(key)
    return hint(*method) if method else {'kind':'unsupported'}
