import unittest

from scripts.build_data import apply_item_data_corrections, deduplicate_item_ids, parse_cargo_recipe_ingredients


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


class ItemIdDeduplicationTests(unittest.TestCase):
    def test_merges_repeated_rows_for_the_same_item(self):
        rows = [
            {"id": "item-100", "name": "Example Item", "description": "", "stats": {"Rarity": "1"}},
            {"id": "item-100", "name": "Example Item", "description": "A source description.", "stats": {"Max stack": "99"}},
        ]
        result = deduplicate_item_ids(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["description"], "A source description.")
        self.assertEqual(result[0]["stats"], {"Rarity": "1", "Max stack": "99"})

    def test_keeps_different_names_with_colliding_source_ids(self):
        rows = [
            {"id": "item-100", "name": "Example Item"},
            {"id": "item-100", "name": "Another Item"},
        ]
        result = deduplicate_item_ids(rows)
        self.assertEqual(len(result), 2)
        self.assertEqual(len({row["id"] for row in result}), 2)
        self.assertEqual(result[1]["id"], "item-100-another-item")



class GlobalItemCorrectionTests(unittest.TestCase):
    def test_acorn_correction_is_applied_to_refreshed_data(self):
        rows = [{
            "id": "item-27", "name": "Acorn", "category": "items",
            "description": "", "stats": {"Internal ID": "27", "Type": "material"},
            "obtaining": [{"method": "Dropped by"}],
        }, {
            "id": "item-28", "name": "Unrelated item", "category": "items",
        }]
        result = apply_item_data_corrections(rows)
        acorn = next(row for row in result if row["id"] == "item-27")
        self.assertEqual(acorn["category"], "seeds")
        self.assertEqual(acorn["stats"]["Type"], "seeds · crafting material")
        self.assertTrue(any(row["method"] == "Chopped from" and row["source"] == "Trees" for row in acorn["obtaining"]))
        self.assertTrue(any(row["method"] == "Shaken from" and row["source"] == "Forest tree" for row in acorn["obtaining"]))
        self.assertTrue(any(row["method"] == "Sold by" and row["source"] == "Dryad" for row in acorn["obtaining"]))
        self.assertEqual(next(row for row in result if row["id"] == "item-28")["category"], "items")


if __name__ == "__main__":
    unittest.main()


class WeaponCategoryTests(unittest.TestCase):
    def test_mechanisms_and_placed_items_are_not_weapons(self):
        from scripts.build_data import type_category

        self.assertEqual(type_category("furniture · mechanism · weapon"), "items")
        self.assertEqual(type_category("weapon · ammunition"), "ammunition")
        self.assertEqual(type_category("weapon · shield"), "accessories")
        self.assertEqual(type_category("weapon · consumable"), "consumables")

    def test_true_weapons_stay_in_weapons(self):
        from scripts.build_data import type_category

        self.assertEqual(type_category("weapon"), "weapons")
        self.assertEqual(type_category("weapon · crafting material"), "weapons")
        self.assertEqual(type_category("weapon · tool"), "weapons")
        self.assertEqual(type_category("tool"), "tools")

    def test_melee_tools_move_to_weapons_and_placed_items_lose_damage(self):
        from scripts.build_data import reclassify_item

        chainsaw = {"name": "Cobalt Chainsaw", "category": "tools", "stats": {"Damage": "23"}}
        reclassify_item(chainsaw)
        self.assertEqual(chainsaw["category"], "weapons")

        pickaxe = {"name": "Iron Pickaxe", "category": "tools", "stats": {"Damage": "5"}}
        reclassify_item(pickaxe)
        self.assertEqual(pickaxe["category"], "tools")

        rocket = {"name": "Red Rocket", "category": "weapons", "stats": {"Damage": "-1"}}
        reclassify_item(rocket)
        self.assertEqual(rocket["category"], "items")
        self.assertNotIn("Damage", rocket["stats"])
