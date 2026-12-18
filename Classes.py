import itertools
import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np
import pandas as pd

import functions as fn

@dataclass
class Experiment:
    name: str
    factor_count: int
    generators: dict[str, dict] = field(default_factory=dict)
    signs: dict[str, int] = field(default_factory=dict)
    plan: pd.DataFrame = field(default_factory=pd.DataFrame)
    coefficients: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def factor_names(self):
        return [f"x{i}" for i in range(1, self.factor_count + 1)]

    @property
    def base_names(self):
        return [x for x in self.factor_names if x not in self.generators]

    @property
    def fraction_degree(self):
        return len(self.generators)

    @property
    def fraction_name(self):
        p = self.fraction_degree
        return {0: "Повний факторний план", 1: "1/2 репліка",
                2: "1/4 репліка", 3: "1/8 репліка"}.get(
                    p, f"1/{2**p} репліка")

    def build_plan(self):
        """Побудова плану за базовими факторами та генераторами."""
        interactions = self.interaction_names
        rows = []
        for levels in itertools.product([-1, 1], repeat=len(self.base_names)):
            row = dict(zip(self.base_names, levels))
            for dependent, generator in self.generators.items():
                value = generator["sign"]
                for factor in generator["factors"]:
                    value *= row[factor]
                value *= self.signs.get(dependent, 1)
                row[dependent] = int(value)
            rows.append({name: int(row[name]) for name in self.factor_names})

        self.plan = pd.DataFrame(rows, columns=self.factor_names)
        self.plan.insert(0, "x0", 1)
        self.plan["y"] = np.nan
        self.invalidate_coefficients()
        self.add_interactions(interactions)
        return self.plan

    @property
    def interaction_names(self):
        """Взаємодії, які явно присутні в плані."""
        return [
            name for name in self.plan.columns
            if isinstance(name, str)
            and re.fullmatch(r"x[1-9]\d*(?::x[1-9]\d*)+", name)
            and all(f in self.factor_names for f in name.split(":"))
        ]

    @property
    def model_columns(self):
        """Вільний член, головні ефекти та лише додані взаємодії."""
        return [name for name in self.plan.columns
                if name in {"x0", *self.factor_names, *self.interaction_names}]

    def invalidate_coefficients(self):
        self.coefficients = pd.DataFrame()
        self.plan.drop(columns=["y_прогноз", "Залишок", "Різниця"],
                       errors="ignore", inplace=True)

    def add_interactions(self, expressions):
        """Додає стовпці взаємодій, зберігаючи введені y."""
        if self.plan.empty:
            raise ValueError("Спочатку побудуйте план.")
        if isinstance(expressions, str):
            expressions = fn.split_interactions(expressions)
        # Спочатку перевіряємо всі вирази, щоб не змінити план частково.
        names = list(dict.fromkeys(
            fn.parse_interaction(expression, self.factor_count)
            for expression in expressions
        ))
        added = [name for name in names if name not in self.plan.columns]
        if added:
            self.invalidate_coefficients()
            for name in added:
                values = self.plan[name.split(":")].prod(axis=1).astype(int)
                self.plan.insert(self.plan.columns.get_loc("y"), name, values)
        return added

    def defining_words(self):
        """Повертає визначальні контрасти, включно з їх добутками."""
        generators = []
        for dependent, gen in self.generators.items():
            sign = gen["sign"] * self.signs.get(dependent, 1)
            word = frozenset(gen["factors"] + [dependent])
            generators.append((sign, word))

        group = {(1, frozenset())}
        for item in generators:
            old = list(group)
            for sign1, word1 in old:
                sign2, word2 = item
                group.add((sign1 * sign2, word1.symmetric_difference(word2)))
        return sorted(
            [(s, w) for s, w in group if w],
            key=lambda item: (len(item[1]), sorted(item[1]))
        )

    def defining_contrast_text(self):
        parts = []
        for sign, word in self.defining_words():
            sign_text = "+" if sign == 1 else "-"
            parts.append(f"{sign_text}I = " + " ".join(sorted(word)))
        return parts

    def alias_group(self, effect):
        """Знаходить аліасний клас заданого ефекту."""
        target = frozenset(effect)
        aliases = {}
        for sign, word in self.defining_words():
            alias_word = target.symmetric_difference(word)
            aliases[tuple(sorted(alias_word))] = sign
        aliases[tuple(sorted(target))] = 1
        return aliases

    def generate_alias_report(self, max_order=3):
        effects = []
        for order in range(1, min(max_order, self.factor_count) + 1):
            effects.extend(itertools.combinations(self.factor_names, order))

        result = []
        visited = set()
        for effect in effects:
            group = self.alias_group(effect)
            key = tuple(sorted(group))
            if key in visited:
                continue
            visited.add(key)
            labels = []
            for factors, sign in sorted(group.items(), key=lambda x: (len(x[0]), x[0])):
                label = ":".join(factors) if factors else "I"
                labels.append(("" if sign == 1 else "-") + label)
            result.append(" = ".join(labels))
        return result

    def calculate_coefficients(self):
        """МНК-оцінки лише для стовпців ефектів, наявних у плані."""
        if self.plan.empty:
            raise ValueError("Спочатку побудуйте план.")
        if self.plan["y"].isna().any():
            raise ValueError("Заповніть усі значення y перед розрахунком.")

        names = self.model_columns
        matrix = self.plan[names]
        y = self.plan["y"].to_numpy(dtype=float)
        values, _, rank, singular = np.linalg.lstsq(
            matrix.to_numpy(dtype=float), y, rcond=None
        )
        fitted = matrix.to_numpy(dtype=float) @ values
        residuals = y - fitted

        self.coefficients = pd.DataFrame({
            "Коефіцієнт": values,
            #"Ранг моделі": [rank] * len(names),
            #"Ідентифікований": [rank == len(names)] * len(names)
        }, index=names)
        self.coefficients.index.name = "Ефект"

        self.plan["y_прогноз"] = fitted
        self.plan["Залишок"] = residuals
        return self.coefficients

    def model_properties(self):
        if self.plan.empty:
            raise ValueError("План ще не побудований.")
        x = self.plan[self.factor_names].to_numpy(dtype=float)
        n, k = x.shape
        gram = np.column_stack([np.ones(n), x]).T @ np.column_stack([np.ones(n), x])
        off_diagonal = gram - np.diag(np.diag(gram))
        orthogonal = np.allclose(off_diagonal, 0)
        balanced = all(
            (self.plan[f] == -1).sum() == (self.plan[f] == 1).sum()
            for f in self.factor_names
        )
        words = self.defining_words()
        resolution = min((len(word) for _, word in words), default=None)
        return {
            "Кількість дослідів": n,
            "Кількість факторів": k,
            "Ступінь дроблення": self.fraction_name,
            "Збалансованість факторів": balanced,
            "Ортогональність головних факторів": orthogonal,
            "Ранг матриці головних факторів": np.linalg.matrix_rank(
                np.column_stack([np.ones(n), x])
            ),
            "Роздільна здатність (resolution)": resolution,
            "Визначальні контрасти": self.defining_contrast_text()
        }

    def predict(self):
        if self.coefficients.empty:
            raise ValueError("Спочатку розрахуйте коефіцієнти.")
        names = list(self.coefficients.index)
        matrix = self.plan[names]
        self.plan["y_прогноз"] = matrix.to_numpy() @ self.coefficients["Коефіцієнт"].to_numpy()
        if self.plan["y"].notna().any():
            self.plan["Різниця"] = self.plan["y"] - self.plan["y_прогноз"]
        return self.plan

    def add_fraction_by_foldover(self):
        """Метод перевалу: змінює знаки базових факторів у кожному рядку.

        Залежні фактори залишаються незмінними. Знаки генераторів
        коригуються, щоб співвідношення відповідали новій репліці.
        """
        if self.plan.empty:
            raise ValueError("Спочатку побудуйте план.")
        base = set(self.base_names)
        new_signs = {
            dependent: self.signs.get(dependent, 1) *
            (-1) ** sum(f in base for f in gen["factors"])
            for dependent, gen in self.generators.items()
        }

        replica = Experiment(
            name=f"{self.name} — перевал",
            factor_count=self.factor_count,
            generators=deepcopy(self.generators),
            signs=new_signs,
        )
        replica.plan = self.plan[["x0", *self.factor_names]].copy()
        replica.plan[self.base_names] = -replica.plan[self.base_names]
        replica.plan["y"] = np.nan
        replica.add_interactions(self.interaction_names)
        return replica

    def save(self, path):
        data = {
            "name": self.name,
            "factor_count": self.factor_count,
            "generators": self.generators,
            "signs": self.signs,
            "plan": self.plan.astype(object).where(pd.notna(self.plan), None).to_dict("records"),
            "coefficients": self.coefficients.reset_index().to_dict("records")
                if not self.coefficients.empty else []
        }
        Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        exp = cls(data["name"], data["factor_count"],
                  data["generators"], data.get("signs", {}))
        exp.plan = pd.DataFrame(data.get("plan", []))
        if data.get("coefficients"):
            coefficients = pd.DataFrame(data["coefficients"]).set_index("Ефект")
            # Старі JSON могли містити коефіцієнти взаємодій, яких немає в плані.
            # Такі оцінки потрібно перерахувати, а не просто видаляти зайві рядки.
            if set(coefficients.index) == set(exp.model_columns):
                exp.coefficients = coefficients
            else:
                exp.invalidate_coefficients()
        return exp