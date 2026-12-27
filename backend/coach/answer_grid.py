"""Dimensions visible in the prompt for entering a matrix or a list.

Use only the exercise template, without consulting a student's variant answer.
"""

from functools import lru_cache

from .variant_reading import expected_shape


@lru_cache(maxsize=128)
def grid_shape(exercise_id):
    from .curriculum import get_exercise
    try:
        ex = get_exercise(exercise_id)
    except ValueError:
        return None
    spec = ex.get('_check')
    if spec and spec['mode'] == 'spectrum':
        return 1, len(spec['matrices']['A'])
    return expected_shape(ex, spec) or None
