import unittest

from scripts.build_data import parse_cargo_recipe_ingredients


class RecipeIngredientParserTests(unittest.TestCase):
    def setUp(self):
        self.items = {
            "Stone Block": {"name": "Stone Block"},
            "Luminite": {"name": "Luminite"},
            "Tungsten Bar": {"name": "Tungsten Bar"},
            "Mug": {"name": "Mug"},
        }

    def test_parses_canonical_args_with_amounts(self):
        row = {"args": "Stone Block¦5^Luminite¦1"}
        self.assertEqual(
            parse_cargo_recipe_ingredients(row, self.items),
            [
                {"name": "Stone Block", "amount": "5"},
                {"name": "Luminite", "amount": "1"},
            ],
        )

    def test_strips_display_metadata(self):
        row = {"args": "Tungsten Bar#i:Tungsten Bar.png#n:old¦2"}
        self.assertEqual(
            parse_cargo_recipe_ingredients(row, self.items),
            [{"name": "Tungsten Bar", "amount": "2"}],
        )

    def test_uses_legacy_ings_when_args_is_missing(self):
        row = {"ings": "¦Mug¦1^¦Stone Block¦4"}
        self.assertEqual(
            parse_cargo_recipe_ingredients(row, self.items),
            [
                {"name": "Mug", "amount": "1"},
                {"name": "Stone Block", "amount": "4"},
            ],
        )

    def test_falls_back_to_names_only_ingredients(self):
        row = {"ingredients": "¦Mug¦^¦Stone Block¦"}
        self.assertEqual(
            parse_cargo_recipe_ingredients(row, self.items),
            [
                {"name": "Mug", "amount": "1"},
                {"name": "Stone Block", "amount": "1"},
            ],
        )

    def test_preserves_unknown_source_names(self):
        row = {"args": "Unindexed Source Ingredient¦3"}
        self.assertEqual(
            parse_cargo_recipe_ingredients(row, self.items),
            [{"name": "Unindexed Source Ingredient", "amount": "3"}],
        )


if __name__ == "__main__":
    unittest.main()
