"""Unclosed decoder environments must not appear as editable mathematics."""
from PIL import Image, ImageDraw
import pytest

from coach import formula_images as fi


@pytest.fixture
def decoded_text_only(monkeypatch):
    """The given decoder output needs no image correction or model."""
    from coach import formula_photo
    monkeypatch.setattr(formula_photo, 'correct_lighting', lambda image: image)


@pytest.mark.parametrize('expr', [
    r'\begin{array}{c}1\\2', r'\begin{array}{c}\end{matrix}', r'\frac{1}{\sqrt{2}',
    r'\end{array}', r'\begin{matrix}\begin{cases}\end{matrix}\end{cases}',
])
def test_incomplete_decode_demands_confirmation(monkeypatch, expr, decoded_text_only):
    monkeypatch.setattr(fi, '_recognize', lambda *args: {'text': expr, 'steps': [expr]})
    out = fi.recognize_formula(None, Image.new('RGB',(100,50),'white'))
    assert out['text'] == '' and out['steps'] == []
    assert 'candidate' not in out['review'] and out['needs_confirmation']


@pytest.mark.parametrize('expr', [
    r'\left\{\begin{array}{cc}x&y\\1&2\end{array}\right.',
    r'\frac{a_{ij}}{\sqrt{1+x^2}}', r'\left\{x\mid x>1\right\}', r'1+1=0',
    r'\begin{aligned}a&=\begin{pmatrix}1\\2\end{pmatrix}\end{aligned}',
])
def test_existing_decodes_preserved(monkeypatch, expr, decoded_text_only):
    monkeypatch.setattr(fi, '_recognize', lambda *args: {'text':expr,'steps':[expr]})
    result = fi.recognize_formula(None, Image.new('RGB',(100,50),'white'))
    assert result['steps'] == [expr] and result['text'] == expr


def test_vertical_strokes_require_correlated_ocr_votes():
    pytest.importorskip('cv2')
    from coach.formula_handwriting import separated_sum
    image = Image.new('RGB',(640,240),'white')
    d = ImageDraw.Draw(image)
    for coords in [(55,40,55,194),(120,122,215,122),(166,60,166,179),
                   (285,40,285,194),(350,99,449,99),(351,152,448,152)]:
        d.line(coords,fill='black',width=5)
    d.ellipse((494,46,591,189),outline='black',width=5)
    def votes(*lines):
        values=iter(lines)
        return lambda *args: [(next(values),.92)]
    ok=separated_sum(image,votes('|+1=0','1+1=0','1+1=0'))
    # Do not make the student's incorrect equality true.
    assert ok['candidate']=='1+1=0' and ok['kind']=='handwriting'
    assert not separated_sum(image,votes('|+|=0','1+1=0','1+1=8'))
    assert not separated_sum(image,votes('|+|=0','|+1=0','|+1=0'))
    d.line((575,16,589,16),fill='black',width=4)
    assert not separated_sum(image,votes('|+1=0','1+1=0','1+1=0'))
