"""An explanation request grounded in arithmetic already checked by the site."""

from . import review_format


def givens(check):
    # Only public operands. Never send the check object, exercise key, distractors,
    # or a hidden solution from the exercise generator.
    allowed = {
        'inner_product': ('u', 'v'), 'projection_line': ('u', 'b'),
        'projection_plane': ('A', 'b'), 'least_squares': ('A', 'b'),
    }
    return {k: [[str(x) for x in row] for row in check['matrices'][k]]
            for k in allowed[check['task']]}


def messages(material, task):
    """Keep copied steps intact, separate from the site's independent calculation."""
    facts = material['已验数值']
    if 'x' in facts:
        focus = (
            '系数为 x，投影为 p=Ax。结合一个内积说明 r=b−Ax 与列空间正交。'
            '用勾股关系说明改成 x+h 后，误差平方是在原值上加 ‖Ah‖²。'
            '最小二乘只要求 Aᵀr=0。请按给出的 r 判断原方程是否有精确解，不要默认系数唯一。'
        )
        ask = '若把系数改为 x+h，误差平方会怎样变？'
    elif 'b−p' in facts:
        product = 'Aᵀ(b−p)' if 'Aᵀ(b−p)' in facts else 'uᵀ(b−p)'
        focus = (
            f'先解释投影 p 属于目标子空间，再用一个内积说明 {product} 为零。'
            '后者表示残差 b−p 和目标子空间正交，不能由此推出残差为零。'
        )
        ask = '只检查残差的正交性够吗？'
    else:
        focus = '用对应分量的乘积解释 uᵀv 的符号，并据实际的和判断正交性。'
        ask = '把一个向量反向，点积怎样变？'
    instruction = (
        '只输出一个合法的 json 对象。' + task +
        '\n只根据已验数值讲解。复算过程由本站提供，不能当成学生已写的步骤。' + focus +
        '\n四个字段均为非空简体中文短句，各不超过 80 字。使用英文半角双引号和逗号。'
        '公式用 Unicode，禁用 LaTeX、反斜线、换行和 Markdown。不要添加 step 或 finding。'
        '\n{"strength":"已满足的条件","issue":"容易混淆的概念","explanation":"用一个已验数值说明理由","next_step":"一个自查问题"}'
    )
    question = {k: material[k] for k in ('题目', '原稿', '规则结论', '核对步号') if k in material}
    if '题设数据' in material:
        question['题设数据'] = material['题设数据']
        from .normal_review import Normal
        if normal := Normal.given(material):
            question['正规方程复算'] = normal.facts()
            instruction += '正规方程已经按列复算。只引用所给数值，不重新抄写矩阵，不换算成小数。'
    elif '公式' in material:
        question['公式'] = material['公式']
    question['等价性核对'] = material['等价性核对']
    question['已验数值'] = facts
    if walk := material.get('复算过程'):
        question['复算过程'] = [row['value'] for row in walk['rows']]
    question['自查方向'] = ask
    question['返回要求'] = (
        '请解释以上已核验结果，只返回一个 JSON 对象，首字符为 {，末字符为 }。'
        '只使用 ' + '、'.join(review_format.FIELDS) + ' 四个键。'
        '直接说公式和数值，不引用原稿编号、步号或行号，不要叙述学生先后做了什么。'
        'issue 只写检验条件，explanation 讲清原理，四项都不重新裁定学生对错。'
        '不要输出其他文字。'
    )
    return instruction, question
