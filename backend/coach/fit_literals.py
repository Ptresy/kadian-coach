"""Read bounded fraction literals in a reply. Never evaluate provider expressions."""
import re

_Q = r'[+-]?[0-9]{1,32}(?:/[0-9]{1,32})?'
_FRACTION = re.compile(r'\\(?:[dt]?frac)(?:\{([+-]?[0-9]{1,32})\}|([0-9]))(?:\{([0-9]{1,32})\}|([0-9]))(?![0-9])')
_COLUMN = re.compile(r'\\begin\{([pb]?matrix)\}([^{}]{1,420})\\end\{\1\}')


def clean(text, *, keep_columns=False):
    text = text.replace('.T', 'ᵀ').replace(r'\mathrm{T}', 'T').replace('^⊤','ᵀ')
    text = text.translate(str.maketrans('（）＝−－，∥', '()=--,‖'))
    text = re.sub(r'\\(?:left|right|bigg?|Bigg?|quad|qquad)(?![a-zA-Z])|(?<!\\)\\[,;!:\s\[\]()$]|\$|\*\*', '', text)
    text = re.sub(r'\\(?:mathbf|boldsymbol|hat)\{([xpArb])\}', r'\1', text)
    text = text.replace('x̂','x').replace(r'\hat x','x').replace(r'\hat{x}','x')
    text = re.sub(r'\^(?:\{(?:\\mathsf\s*\{?T\}?|\\top|T)\}|\\top|T)', 'ᵀ', text)
    text = re.sub(r'\\(?:[lr]?Vert|\|)|\|\|', '‖', text)
    text = text.replace('_{2}', '_2').replace('₂', '_2')
    text = re.sub(r'\^(?:\{2\}|2(?!\d))','²',text)
    text = _FRACTION.sub(lambda m: (m[1] or m[2])+'/'+(m[3] or m[4]), text)
    text = re.sub(r'[ \t\r]+', ' ', text)
    text = re.sub(r'(?<![0-9]) | (?![0-9])', '', text)

    def column(m):
        values = re.split(r'\\\\(?:\[[0-9]{1,2}pt\])?', m[2].strip())
        if 2 <= len(values) <= 4 and all(re.fullmatch(_Q, n.strip()) for n in values):
            return '(' + ','.join(n.strip() for n in values) + ')'
        return m[0]

    if not keep_columns:
        text = _COLUMN.sub(column, text)
    return text.replace(r'\neq', '≠')
