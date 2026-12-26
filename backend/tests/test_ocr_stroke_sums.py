"""Sparse pen input can hallucinate an array even when its TeX is well formed."""
from PIL import Image, ImageDraw
import pytest
from coach import formula_images as fi


def pen_image():
    im = Image.new('RGB', (960, 360), 'white')
    draw = ImageDraw.Draw(im)
    for points in (
        [(200,90),(200,261)], [(270,175),(380,175)], [(325,110),(325,239)],
        [(456,90),(456,261)], [(530,152),(642,152)], [(530,198),(642,198)],
        [(717,115),(748,93),(782,95),(809,126),(802,149),(715,255),(813,255)],
    ):
        draw.line(points, width=7, fill='black')
    return im


def test_double_stem_review_precedes_unrelated_arrow_decode(monkeypatch):
    pytest.importorskip('cv2')
    tokens = {48:'|+|=2', 70:'1+1=2', 82:'1+|=2', 76:'1+1=2', 86:'1+1=2'}
    def reader(view, detect):
        assert not detect
        return [(tokens.get(view.height-16, ''), .88)]
    monkeypatch.setattr(fi, '_recognize', lambda *args: pytest.fail('unrelated formula decoder'))
    result = fi.recognize_formula(None, pen_image(), reader, isolated=True)
    assert result['needs_confirmation'] and not result['steps'] and not result['text']
    assert result['review']['candidate'] == '1+1=2'


def test_disagreeing_numeric_result_is_not_repaired():
    pytest.importorskip('cv2')
    from coach.formula_handwriting import separated_sum
    for extra, score in [('1+1=3', .98), ('1+1=2', .54), ('I+I=2', .99)]:
        tokens = {48:'|+|=2', 70:'1+1=2', 82:'1+|=2'}
        def reader(view, detect):
            height = view.height - 16
            return [(tokens.get(height, extra), .92 if height in tokens else score)]
        assert separated_sum(pen_image(), reader) is None


@pytest.mark.parametrize('votes', [
    ('|+|=2',) * 6,
    ('|+1=3', '1+1=3', '1+1=2'),
    ('|+|=2', '1+|=2', '1+|=2', '1+1=2', '1+|=2', '|+1=2'),
])
def test_weak_or_conflicting_reads_stay_editable_without_inventing_a_value(monkeypatch, votes):
    pytest.importorskip('cv2')
    readings = iter(votes)
    monkeypatch.setattr(fi, '_recognize', lambda *_: pytest.fail('cannot turn this into an array'))
    result = fi.recognize_formula(None, pen_image(), lambda *_: [(next(readings), .9)])
    assert result['needs_confirmation'] and not result['text'] and not result['steps']
    assert not result['review'].get('candidate') and not result['review'].get('choices')


def test_low_second_vote_after_a_vertical_stroke_never_autofills():
    pytest.importorskip('cv2')
    from coach.formula_handwriting import separated_sum
    votes = iter([('|+|=2', .88), ('1+|=2', .799)])
    result = separated_sum(pen_image(), lambda *_: [next(votes)], allow_uncertain=True)
    assert result['kind'] == 'handwriting' and 'candidate' not in result


@pytest.mark.parametrize('extra', [
    (170,62,195,62), (223,217,234,217), (535,105,645,105), (329,70,329,95),
])
def test_extra_strokes_reject_sum_shortcut_without_querying_reader(extra):
    pytest.importorskip('cv2')
    from coach.formula_handwriting import separated_sum
    img = pen_image()
    ImageDraw.Draw(img).line(extra, fill='black', width=5)
    assert separated_sum(img, lambda *_: pytest.fail('geometry must reject this')) is None


@pytest.mark.parametrize('text,broken', [
    (r'\left( 1+2', True),
    (r'\left| \begin{matrix}a & b \\ c & d\end{matrix}', True),
    (r'\left. x \right|_0^1', False),
    (r'\left\{\frac{a}{b}\right.', False),
    (r'\leftarrow R_2 \rightarrow \leftrightarrow', False),
    (r'\left( a+\left[ b\right] \right)', False),
    (r'\left(\frac{x\right)}{y}', True),
    (r'R_2 \right)', True),
])
def test_delimiter_scope_does_not_confuse_arrows(text, broken):
    assert fi._incomplete_groups(text) == broken
