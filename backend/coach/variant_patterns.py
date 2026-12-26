"""Small integer givens that change the mathematics of an independent check.

Use the caller's private Random instance. Keep the original classroom examples
and stored attempts independent of this generator.
"""

import sympy as sp


def _sign(rng):
    return rng.choice((-1, 1))


def _permuted(a, rng):
    order = rng.sample(range(a.rows), a.rows)
    return a.extract(order, order)


def augmented(q, rng):
    """With or without a second pivot, independently vary consistency."""
    d = rng.choice((0, 1))
    s, t = _sign(rng), _sign(rng)
    a = sp.Matrix([[1, q], [s, s * (q + d)], [t, t * (q - d)]])
    b = a * sp.Matrix([rng.randint(-3, 3), _sign(rng)])
    # The first two equations imply the third for either value of d.
    b[2] += rng.choice((0, _sign(rng)))
    order = rng.sample(range(3), 3)
    return a.extract(order, [0, 1]), b.extract(order, [0])


def ranked_rows(q, cols, rng):
    """Build three nonzero rows with one, two or three independent pivots."""
    rank = rng.randint(1, 3)
    first = [1, q, _sign(rng), _sign(rng) * rng.randint(1, 3)]
    second = [0, _sign(rng), rng.randint(-2, 2), _sign(rng)]
    third = [0, 0, _sign(rng), rng.randint(-2, 2)]
    basis = sp.Matrix([first, second, third])[:, :cols]
    # A triangular row mixture preserves the rank. With rank=1 both
    # lower rows must still be nonzero multiples of the first.
    mix = sp.Matrix(
        [
            [1, 0, 0],
            [_sign(rng), int(rank >= 2), 0],
            [_sign(rng), _sign(rng) if rank >= 2 else 0, int(rank == 3)],
        ]
    )
    return (mix * basis).extract(rng.sample(range(3), 3), rng.sample(range(cols), cols))


def plane_pair(q, rng):
    k = rng.choice((-2, -1, 1, 2))
    delta = rng.choice((0, 0, -3, -1, 1, 3))
    a = _sign(rng) * rng.randint(1, 2)
    return sp.Matrix([[a, q], [k * a, k * q + delta]])


def dot_pair(q, rng):
    b, c = _sign(rng), _sign(rng) * rng.randint(1, 3)
    offset = rng.choice((0, _sign(rng) * rng.randint(1, 6), _sign(rng) * rng.randint(1, 6)))
    rows = rng.sample(range(3), 3)
    uv = sp.Matrix([[1, c - q * b + offset], [q, b], [-1, c]]).extract(rows, [0, 1])
    return uv[:, 0], uv[:, 1]


def single_eigenvalue(q, rng):
    """All three algebraic roots are q. The nilpotent part has rank 0, 1 or 2."""
    rank = rng.choice((0, 1, 1, 2, 2))
    a = q * sp.eye(3)
    if rank:
        a[0, 1], a[0, 2] = _sign(rng), rng.randint(-2, 2)
    if rank == 2:
        a[1, 2] = _sign(rng) * rng.randint(1, 2)
    return _permuted(a, rng)


def minor_pair(q, rng):
    # Some nonsingular matrices have a zero first leading minor.
    # Avoid the authored matrix [[2,1],[1,3]] even at the smallest scale.
    a = rng.choice((0, q + 1, q + 1, -q))
    b = rng.choice((-q - 1, q + 1, -1, 1))
    c = rng.choice((q + 1, q + 1, -q - 1, q + 2))
    return sp.Matrix([[a, b], [b, c]])


def inertia_form(q, rng, *, mixed):
    if mixed:
        # The first block has determinant -q²-1. The new direction
        # may add either sign or lie in the kernel.
        last = rng.randint(-1, 1) * rng.randint(1, 4)
        a = sp.Matrix([[q, 1, 0], [1, -q, 0], [0, 0, last]])
        signs = (1, -1, last)
    else:
        # ±((qx+y)² + d x²) spans definite, semidefinite and mixed cases.
        d, s = rng.randint(-1, 1), _sign(rng)
        a = s * sp.Matrix([[q * q + d, q], [q, 1]])
        signs = (s * d, s)
    counts = [sum(v > 0 for v in signs), sum(v < 0 for v in signs), signs.count(0)]
    return _permuted(a, rng), sp.Matrix([counts])


def positive_form(q, rng):
    """Test the boundary as well as matrices with a negative direction."""
    last = rng.choice((1, 2, 0, -1))
    pivots = [q, q + 1, last]
    if rng.choice((True, False)):
        rng.shuffle(pivots)
    change = sp.Matrix([[1, _sign(rng), rng.randint(-1, 1)], [0, 1, _sign(rng)], [0, 0, 1]])
    return change.T * sp.diag(*pivots) * change


def free_rhs(a, rng):
    """Vary both constraints. The first two columns form a triangular pivot block."""
    return a * sp.Matrix([rng.choice((-3, -1, 1, 3)), rng.choice((-2, -1, 1, 3)), 0])


def representation(q, rng):
    s, t = _sign(rng), rng.randint(-1, 1)
    a = sp.Matrix([[1, s], [t, q + s * t]])  # det = q
    return a, a * sp.Matrix([rng.randint(-3, 3), rng.choice((-2, 0, 1, 2))])


def column_plane(q, rng):
    # z = a*x + b*y. Change the plane as well as its generating set.
    a = _sign(rng) * rng.randint(2, 5)
    b = rng.randint(-3, 3)
    basis = sp.Matrix([[1, 0], [0, 1], [a, b]])
    columns = basis * sp.Matrix([[1, 0, _sign(rng)], [rng.randint(-1, 1), 1, q]])
    return columns.extract([0, 1, 2], rng.sample(range(3), 3))


def triangular(q, rng):
    gap = rng.randint(1, 3)
    shear = _sign(rng) * (gap + rng.randint(1, 4))
    a = sp.Matrix([[q, shear], [0, q + gap]])
    return _permuted(a, rng), q + gap


def symmetric(q, rng):
    # A rank-one update has eigenvectors v and v⊥, both rational.
    v = sp.Matrix(rng.sample([1, _sign(rng) * rng.randint(2, 5)], 2))
    a = q * sp.eye(2) + v * v.T
    return a, rng.choice((q, q + int(v.dot(v))))


def repeated_space(q, rng):
    # P = u vᵀ is idempotent since vᵀu=1. Its kernel is a variable
    # plane, and the complementary direction u is an eigenvector.
    x, y = _sign(rng) * rng.randint(1, 3), rng.randint(-2, 2)
    k = _sign(rng)
    v = sp.Matrix([x, y, 1])
    u = sp.Matrix([1, k, 1 - x - y * k])
    return q * sp.eye(3) + rng.choice((-1, 1, 2)) * u * v.T


def defective(q, rng):
    # A nonzero square-zero perturbation: the only eigendirection is u.
    a, b = rng.sample([1, _sign(rng) * rng.randint(1, 4)], 2)
    return q * sp.eye(2) + _sign(rng) * sp.Matrix([a, b]) * sp.Matrix([[-b, a]])
