import re
import Classes as cl

def parse_generator(expression, factor_count, dependent):
    """Розбір виразу на кшталт -x1*x2*x3 без використання eval()."""
    expression = expression.replace(" ", "").lower()
    sign = -1 if expression.startswith("-") else 1
    expression = expression.lstrip("+-")
    factors = expression.split("*")
    valid = {f"x{i}" for i in range(1, factor_count + 1)}
    if not factors or any(f not in valid for f in factors):
        raise ValueError("Некоректний генератор. Приклад: -x1*x2*x3")
    if dependent in factors or len(set(factors)) != len(factors):
        raise ValueError("Залежний фактор не може входити до правої частини; повтори заборонені.")
    return {"sign": sign, "factors": factors}


def split_interactions(text):
    """Розділяє перелік взаємодій комами, крапками з комою або пробілами."""
    text = re.sub(r"\s*([*:])\s*", r"\1", text.strip())
    return [item for item in re.split(r"[,;\s]+", text) if item]


def parse_interaction(expression, factor_count):
    """Приймає x1*x2, x1:x2 або x1x2 і повертає канонічне ім'я."""
    expression = re.sub(r"\s+", "", expression.lower())
    factor_pattern = r"x[1-9]\d*"
    if not re.fullmatch(rf"{factor_pattern}(?:[*:]?{factor_pattern})+", expression):
        raise ValueError("Некоректна взаємодія. Приклад: x1*x2 або x1*x2*x3.")
    factors = [int(f[1:]) for f in re.findall(factor_pattern, expression)]
    if max(factors) > factor_count:
        raise ValueError("Взаємодія містить фактор, якого немає в плані.")
    if len(set(factors)) != len(factors):
        raise ValueError("Фактори у взаємодії не повинні повторюватися.")
    return ":".join(f"x{i}" for i in sorted(factors))


def input_interactions(exp):
    text = input(
        "Введіть взаємодії через кому (наприклад x1*x2, x1*x2*x3), "
        "або Enter, щоб пропустити: "
    )
    return exp.add_interactions(text)


def create_experiment():
    name = input("Назва експерименту: ").strip() or "Експеримент"
    k = int(input("Кількість факторів: "))
    if k < 2:
        raise ValueError("Потрібно щонайменше два фактори.")

    print("\nСтупінь дроблення:")
    print("0 — повний факторний план")
    print("1 — 1/2 репліка")
    print("2 — 1/4 репліка")
    print("3 — 1/8 репліка")
    p = int(input("Введіть ступінь дроблення: "))
    if not 0 <= p < k:
        raise ValueError("Некоректний ступінь дроблення.")

    generators = {}
    for i in range(k - p + 1, k + 1):
        dependent = f"x{i}"
        expression = input(
            f"Генератор для {dependent} (наприклад x1*x2 або -x1*x2*x3): "
        )
        generators[dependent] = parse_generator(expression, k, dependent)

    exp = cl.Experiment(name, k, generators)
    exp.build_plan()
    input_interactions(exp)
    return exp


def show_menu():
    print("1  — Створити новий експеримент")
    print("2  — Показати список експериментів")
    print("3  — Показати план, генератори та визначальні контрасти")
    print("4  — Ввести або змінити результати y")
    print("5  — Розрахувати коефіцієнти регресії")
    print("6  — Перевірити властивості плану")
    print("7  — Показати змішування структури ефектів")
    print("8  — Прогнозування та порівняння з реальними y")
    print("9 — Зберегти експеримент у JSON")
    print("10 — Завантажити експеримент із JSON")
    print("11 — Додати взаємодії факторів до плану")
    print("12 — Вихід")


def choose_experiment(experiments):
    if not experiments:
        print("Немає створених експериментів.")
        return None
    for i, exp in enumerate(experiments):
        print(f"{i}: {exp.name} ({exp.fraction_name})")
    index = int(input("Оберіть номер експерименту: "))
    return experiments[index]