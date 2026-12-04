import math


G = 9.81
EPSILON = 1e-8


def read_number(prompt, allow_unknown=False):
    while True:
        text = input(prompt).strip().replace(",", ".")
        if allow_unknown and text == "-":
            return None
        try:
            value = float(text)
            if not math.isfinite(value):
                raise ValueError
            return value
        except ValueError:
            print("Hiba: érvényes számot vagy '-' jelet adjon meg.")


def read_values(fields):
    values = {}
    unknown = []
    for name, label, unit in fields:
        value = read_number(f"Adja meg a '{name}' értékét ({unit}) vagy '-': ", True)
        if value is None:
            unknown.append(name)
        else:
            values[name] = value
    return values, unknown


def gauss_solve(matrix, right):
    """Solve a small linear system, returning None for singular or inconsistent systems."""
    n = len(right)
    augmented = [row[:] + [right[i]] for i, row in enumerate(matrix)]

    for column in range(n):
        pivot = max(range(column, n), key=lambda row: abs(augmented[row][column]), default=column)
        if abs(augmented[pivot][column]) < EPSILON:
            return None
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]

        pivot_value = augmented[column][column]
        augmented[column] = [item / pivot_value for item in augmented[column]]

        for row in range(n):
            if row != column:
                factor = augmented[row][column]
                if abs(factor) > EPSILON:
                    augmented[row] = [
                        augmented[row][item] - factor * augmented[column][item]
                        for item in range(n + 1)
                    ]

    return [augmented[row][n] for row in range(n)]


def matrix_rank(matrix):
    if not matrix:
        return 0
    rows = [row[:] for row in matrix]
    row_count = len(rows)
    column_count = len(rows[0])
    rank = 0

    for column in range(column_count):
        pivot = next((row for row in range(rank, row_count) if abs(rows[row][column]) > EPSILON), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        pivot_value = rows[rank][column]
        rows[rank] = [value / pivot_value for value in rows[rank]]
        for row in range(row_count):
            if row != rank and abs(rows[row][column]) > EPSILON:
                factor = rows[row][column]
                rows[row] = [rows[row][item] - factor * rows[rank][item] for item in range(column_count)]
        rank += 1
        if rank == row_count:
            break
    return rank


def newton_solve(values, unknown_names, equations):
    if not unknown_names:
        return []
    if len(unknown_names) > 3:
        return None

    starts = [-100.0, -10.0, -1.0, 0.0, 1.0, 10.0, 100.0]
    solutions = []

    def residual(point):
        state = values.copy()
        state.update(zip(unknown_names, point))
        return [equation(state) for equation in equations]

    def has_physical_values(point):
        if "t" in unknown_names:
            if point[unknown_names.index("t")] < -EPSILON:
                return False
        return all(math.isfinite(value) for value in point)

    for initial in itertools_product(starts, repeat=len(unknown_names)):
        point = list(initial)
        converged = False

        for _ in range(60):
            residuals = residual(point)
            if max((abs(value) for value in residuals), default=0.0) < 1e-7:
                converged = True
                break

            jacobian = []
            for equation_index in range(len(equations)):
                jacobian.append([])
                for column, name in enumerate(unknown_names):
                    step = max(1e-6, abs(point[column]) * 1e-6)
                    plus = point.copy()
                    minus = point.copy()
                    plus[column] += step
                    minus[column] -= step
                    derivative = (residual(plus)[equation_index] - residual(minus)[equation_index]) / (2 * step)
                    jacobian[-1].append(derivative)

            normal_matrix = [
                [
                    sum(jacobian[row][left] * jacobian[row][right] for row in range(len(jacobian)))
                    for right in range(len(point))
                ]
                for left in range(len(point))
            ]
            normal_right = [
                -sum(jacobian[row][column] * residuals[row] for row in range(len(jacobian)))
                for column in range(len(point))
            ]
            delta = gauss_solve(normal_matrix, normal_right)
            if jacobian and len(jacobian[0]) == len(point) and delta is None:
                break
            if delta is None:
                break
            point = [point[index] + delta[index] for index in range(len(point))]
            if max((abs(delta_value) for delta_value in delta), default=0.0) < 1e-9:
                if max((abs(value) for value in residual(point)), default=0.0) < 1e-7:
                    converged = True
                    break

        if not converged or not has_physical_values(point):
            continue

        state = values.copy()
        state.update(zip(unknown_names, point))
        final_residuals = [equation(state) for equation in equations]
        if max((abs(value) for value in final_residuals), default=0.0) > 1e-5:
            continue

        duplicate = any(
            all(abs(point[index] - existing[index]) < 1e-5 for index in range(len(point)))
            for existing in solutions
        )
        if not duplicate:
            solutions.append(point)

    if not solutions:
        return None

    solution = solutions[0]
    state = values.copy()
    state.update(zip(unknown_names, solution))
    jacobian = []
    for equation in equations:
        row = []
        for column in range(len(unknown_names)):
            plus = solution.copy()
            minus = solution.copy()
            step = max(1e-6, abs(solution[column]) * 1e-6)
            plus[column] += step
            minus[column] -= step
            plus_state = values.copy()
            minus_state = values.copy()
            plus_state.update(zip(unknown_names, plus))
            minus_state.update(zip(unknown_names, minus))
            row.append((equation(plus_state) - equation(minus_state)) / (2 * step))
        jacobian.append(row)

    if matrix_rank(jacobian) < len(unknown_names):
        return "underdetermined"
    return solutions


def itertools_product(values, repeat):
    if repeat == 0:
        yield ()
        return
    for value in values:
        for rest in itertools_product(values, repeat=repeat - 1):
            yield (value,) + rest


def print_solution(values, unknown_names, solutions):
    units = {
        "v": "m/s", "v0": "m/s", "vx": "m/s", "vy": "m/s",
        "a": "m/s2", "t": "s", "s": "m", "h": "m", "x": "m",
        "g": "m/s2",
    }
    labels = {
        "v": "a sebesség (v)",
        "v0": "a kezdősebesség (v0)",
        "vx": "a vízszintes sebesség (vx)",
        "vy": "a függőleges sebesség (vy)",
        "a": "a gyorsulás (a)",
        "t": "az idő (t)",
        "s": "a megtett út (s)",
        "h": "a magasság (h)",
        "x": "a vízszintes elmozdulás (x)",
        "g": "a gravitációs gyorsulás (g)",
    }

    for solution_index, point in enumerate(solutions, start=1):
        prefix = f"{solution_index}. " if len(solutions) > 1 else ""
        state = values.copy()
        state.update(zip(unknown_names, point))
        for name in unknown_names:
            value = state[name]
            rounded = 0.0 if abs(value) < 0.0000005 else value
            print(f"{prefix}{labels[name]} értéke: {rounded:.6g} {units[name]}")


def solve_model(fields, equations, extra_values=None):
    values, unknown_names = read_values(fields)
    if extra_values:
        values.update(extra_values)
    if not unknown_names:
        print("Nem került ismeretlen érték megadásra.")
        return
    if not values:
        print("Nincs elegendő adat: adjon meg legalább egy ismert értéket.")
        return
    if len(unknown_names) > len(equations):
        print("Nincs elegendő független adat: több ismeretlen maradt.")
        print("Adjon meg legalább annyi független, pontos adatot, amennyi az ismeretlen.")
        return

    solutions = newton_solve(values, unknown_names, equations)
    if solutions == "underdetermined":
        print("Nincs elegendő független adat: több ismeretlen maradt.")
        print("Adjon meg legalább annyi független, pontos adatot, amennyi az ismeretlen.")
    elif not solutions:
        print("Nincs valós fizikai megoldás, vagy nincs elegendő adat.")
    else:
        print_solution(values, unknown_names, solutions)


def uniform_motion():
    solve_model(
        [
            ("v", "sebesség", "m/s"),
            ("t", "idő", "s"),
            ("s", "út", "m"),
        ],
        [lambda state: state["s"] - state["v"] * state["t"]],
    )


def accelerated_motion():
    solve_model(
        [
            ("v0", "kezdősebesség", "m/s"),
            ("v", "végsebesség", "m/s"),
            ("a", "gyorsulás", "m/s2"),
            ("t", "idő", "s"),
            ("s", "út", "m"),
        ],
        [
            lambda state: state["v"] - state["v0"] - state["a"] * state["t"],
            lambda state: state["s"] - state["v0"] * state["t"] - 0.5 * state["a"] * state["t"] ** 2,
        ],
    )


def free_fall():
    solve_model(
        [
            ("t", "idő", "s"),
            ("h", "magasság", "m"),
            ("v", "ütközési sebesség", "m/s"),
        ],
        [
            lambda state: state["h"] - 0.5 * G * state["t"] ** 2,
            lambda state: state["v"] - G * state["t"],
        ],
    )


def vertical_throw():
    solve_model(
        [
            ("v0", "kezdősebesség", "m/s"),
            ("v", "pillanatnyi sebesség", "m/s"),
            ("t", "idő", "s"),
            ("h", "magasságváltozás", "m"),
        ],
        [
            lambda state: state["h"] - state["v0"] * state["t"] + 0.5 * G * state["t"] ** 2,
            lambda state: state["v"] - state["v0"] + G * state["t"],
        ],
    )


def horizontal_throw():
    solve_model(
        [
            ("v0", "vízszintes kezdősebesség", "m/s"),
            ("t", "repülési idő", "s"),
            ("x", "vízszintes elmozdulás", "m"),
            ("h", "magasságváltozás", "m"),
            ("vy", "függőleges sebesség", "m/s"),
        ],
        [
            lambda state: state["x"] - state["v0"] * state["t"],
            lambda state: state["h"] - 0.5 * G * state["t"] ** 2,
            lambda state: state["vy"] - G * state["t"],
        ],
    )


def main():
    print("Fizikai mozgásérték-számító")
    print("1. Egyenes vonalú egyenletes mozgás")
    print("2. Egyenes vonalú egyenletesen változó mozgás")
    print("3. Szabadesés")
    print("4. Függőleges hajítás")
    print("5. Vízszintes hajítás")

    model = input("Válasszon modellt (1-5): ").strip()
    if model == "1":
        uniform_motion()
    elif model == "2":
        accelerated_motion()
    elif model == "3":
        free_fall()
    elif model == "4":
        vertical_throw()
    elif model == "5":
        horizontal_throw()
    else:
        print("Hiba: a modell csak 1, 2, 3, 4 vagy 5 lehet.")


if __name__ == "__main__":
    main()
