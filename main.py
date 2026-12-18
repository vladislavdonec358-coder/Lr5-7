import json
import Classes as cl
import functions as fn

experiments = []
active = None

while True:
    fn.show_menu()
    choice = input("Виберіть операцію: ").strip()

    try:
        match choice:
            case "1":
                active = fn.create_experiment()
                experiments.append(active)
                print("\nПлан створено:")
                print(active.plan.to_string(index=False))

            case "2":
                if not experiments:
                    print("Список експериментів порожній.")
                for i, exp in enumerate(experiments):
                    print(f"{i}: {exp.name} | {exp.fraction_name} | "
                            f"{len(exp.plan)} дослідів")

            case "3":
                active = fn.choose_experiment(experiments)
                if active:
                    print("\nПлан експерименту:")
                    print(active.plan.to_string(index=False))
                    print("\nГенеруючі співвідношення:")
                    for dependent, gen in active.generators.items():
                        sign = "-" if gen["sign"] * active.signs.get(dependent, 1) < 0 else ""
                        print(f"{dependent} = {sign}{'*'.join(gen['factors'])}")
                    print("\nВизначальні контрасти:")
                    for item in active.defining_contrast_text():
                        print(item)

            case "4":
                active = fn.choose_experiment(experiments)
                if active:
                    print("Введіть y у порядку рядків плану, через пробіл:")
                    values = list(map(float, input().split()))
                    if len(values) != len(active.plan):
                        raise ValueError(f"Потрібно {len(active.plan)} значень.")
                    active.plan["y"] = values
                    active.invalidate_coefficients()
                    print(active.plan.to_string(index=False))

            case "5":
                active = fn.choose_experiment(experiments)
                if active:
                    print(active.calculate_coefficients().to_string())

            case "6":
                active = fn.choose_experiment(experiments)
                if active:
                    for key, value in active.model_properties().items():
                        print(f"{key}: {value}")

            case "7":
                active = fn.choose_experiment(experiments)
                if active:
                    order = int(input("Максимальний порядок ефектів для звіту: "))
                    for alias in active.generate_alias_report(order):
                        print(alias)

            case "8":
                active = fn.choose_experiment(experiments)
                if active:
                    print(active.predict().to_string(index=False))

            case "9":
                active = fn.choose_experiment(experiments)
                if active:
                    path = input("Ім'я файлу (наприклад experiment.json): ").strip()
                    active.save(path)
                    print("Експеримент збережено.")

            case "10":
                path = input("Шлях до JSON-файлу: ").strip()
                active = cl.Experiment.load(path)
                experiments.append(active)
                print("Експеримент завантажено.")

            case "11":
                active = fn.choose_experiment(experiments)
                if active:
                    added = fn.input_interactions(active)
                    if added:
                        print("Додано: " + ", ".join(added))
                    else:
                        print("Нових взаємодій не додано.")
                    print(active.plan.to_string(index=False))

            case "12":
                print("Завершення роботи.")
                break

            case _:
                print("Невідома команда.")

    except (ValueError, IndexError, KeyError, OSError, json.JSONDecodeError) as error:
        print(f"Помилка: {error}")
