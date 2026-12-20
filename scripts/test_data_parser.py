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


class EntityVariantMergeTests(unittest.TestCase):
    def test_wall_variant_merges_into_singular_enemy(self):
        from scripts.build_data import merge_entity_variants

        base = {
            "id": "enemy-crawler", "name": "Crawler", "category": "enemies",
            "description": "", "stats": {"Defense": "8"}, "drops": [],
        }
        variant = {
            "id": "enemy-crawler-wall", "name": "Crawlers on Walls", "category": "enemies",
            "description": "Wall-dwelling form.", "stats": {"Damage": "12"},
            "drops": [{"item": "Gel", "quantity": "1"}],
        }
        result = merge_entity_variants([base, variant])
        self.assertEqual([row["name"] for row in result], ["Crawler"])
        self.assertEqual(base["stats"], {"Defense": "8", "Damage": "12"})
        self.assertEqual(base["description"], "Wall-dwelling form.")
        self.assertEqual(base["drops"], [{"item": "Gel", "quantity": "1"}])

    def test_parenthesized_on_wall_crawler_merges_into_base_crawler(self):
        from scripts.build_data import merge_entity_variants

        crawler = {
            "id": "npc-blood-crawler", "name": "Blood Crawler",
            "category": "enemies",
            "stats": {"Life": "60", "Defense": "8", "Contact damage": "30"},
        }
        wall_form = {
            "id": "npc-blood-crawler-on-wall", "name": "Blood Crawler (On Wall)",
            "category": "enemies",
            "stats": {"Life": "60 · Expert 120 · Master 180",
                      "Defense": "8", "Contact damage": "30 · Expert 60 · Master 90"},
            "drops": [{"item": "Vertebra", "chance": "1/2"}],
        }
        result = merge_entity_variants([crawler, wall_form])
        self.assertEqual(len(result), 1)
        self.assertIs(result[0], crawler)
        self.assertEqual(crawler["stats"]["Life"], "60")
        self.assertEqual(crawler["stats"]["Contact damage"], "30")
        self.assertEqual(crawler["drops"], [{"item": "Vertebra", "chance": "1/2"}])
        self.assertNotIn("Blood Crawler (On Wall)", [row["name"] for row in result])

    def test_all_on_wall_enemy_records_merge_and_keep_form_stats(self):
        from scripts.build_data import merge_entity_variants

        cases = [
            ("Sand Poacher", "Sand Poacher (On Wall)"),
            ("Jungle Creeper", "Jungle Creeper (On Wall)"),
            ("Black Recluse", "Black Recluse (On Wall)"),
            ("Wall Creeper", "Wall Creeper (On Wall)"),
            ("Blood Crawler", "Blood Crawler (On Wall)"),
        ]
        for index, (base_name, wall_name) in enumerate(cases):
            with self.subTest(enemy=base_name):
                base = {"id": f"base-{index}", "name": base_name, "category": "enemies",
                        "stats": {"Life": "100"}}
                wall = {"id": f"wall-{index}", "name": wall_name, "category": "enemies",
                        "stats": {"Life": "100 · Expert 200", "Defense": "8"}}
                result = merge_entity_variants([base, wall])
                self.assertEqual([row["name"] for row in result], [base_name])
                self.assertEqual(base["variants"][0]["name"], "On Wall")
                self.assertEqual(base["variants"][0]["stats"]["Life"], "100 · Expert 200")
                self.assertEqual(base["variants"][0]["stats"]["Defense"], "8")

    def test_wall_phrase_with_the_is_supported(self):
        from scripts.build_data import merge_entity_variants

        base = {"id": "crawler", "name": "Crawler", "category": "enemies", "stats": {}}
        wall = {"id": "crawler-wall", "name": "Crawler (On the Wall)",
                "category": "enemies", "stats": {"Defense": "8"}}
        result = merge_entity_variants([base, wall])
        self.assertEqual([row["name"] for row in result], ["Crawler"])
        self.assertEqual(base["variants"][0]["name"], "On Wall")

    def test_wall_forms_support_both_parenthesized_and_plural_names(self):
        from scripts.build_data import merge_entity_variants

        base = {"id": "crawler", "name": "Crawler", "category": "enemies", "stats": {}}
        variants = [
            {"id": "crawler-wall", "name": "Crawler (On Wall)", "category": "enemies",
             "stats": {"Defense": "8"}},
            {"id": "crawlers-walls", "name": "Crawlers on Walls", "category": "enemies",
             "stats": {"Damage": "12"}},
        ]
        result = merge_entity_variants([base, *variants])
        self.assertEqual([row["name"] for row in result], ["Crawler"])
        self.assertEqual(base["stats"], {"Defense": "8", "Damage": "12"})

    def test_parts_variant_merges_into_base_entity(self):
        from scripts.build_data import merge_entity_variants

        base = {"id": "enemy-blood-eel", "name": "Blood Eel", "category": "enemies", "stats": {}}
        parts = {
            "id": "enemy-blood-eel-parts", "name": "Blood Eel Parts", "category": "enemies",
            "stats": {"Damage": "30"},
        }
        result = merge_entity_variants([parts, base])
        self.assertEqual(len(result), 1)
        self.assertIs(result[0], base)
        self.assertEqual(base["stats"]["Damage"], "30")

    def test_variant_does_not_merge_across_categories(self):
        from scripts.build_data import merge_entity_variants

        base = {"id": "npc-example", "name": "Crawler", "category": "npcs"}
        variant = {"id": "enemy-example", "name": "Crawler on Walls", "category": "enemies"}
        self.assertEqual(len(merge_entity_variants([base, variant])), 2)

    def test_armored_skeleton_heavy_form_merges_and_bone_family_keeps_shared_stats(self):
        from scripts.build_data import merge_bone_family_variants

        armored = {
            "id": "npc-armored-skeleton", "name": "Armored Skeleton",
            "category": "enemies", "stats": {"Life": "260", "Defense": "28"},
        }
        heavy = {
            "id": "npc-armored-skeleton-heavy-skeleton",
            "name": "Armored Skeleton (Heavy Skeleton)", "category": "enemies",
            "stats": {"Life": "400 · Expert 800 · Master 1200", "Defense": "32",
                      "Contact damage": "50 · Expert 101 · Master 151",
                      "Environment": "Cavern"},
        }
        rusty = {
            "id": "npc-rusty-armored-bones", "name": "Rusty Armored Bones",
            "category": "enemies", "stats": {},
        }
        rusty_variants = [
            {"id": "rusty-axe", "name": "Rusty Armored Bones (Axe Rusty Armored Bones)",
             "category": "enemies", "stats": {"Type": "undead Enemy", "Environment": "Dungeon",
             "Life": "550", "Defense": "34"}},
            {"id": "rusty-flail", "name": "Rusty Armored Bones (Flail Rusty Armored Bones)",
             "category": "enemies", "stats": {"Type": "undead Enemy", "Environment": "Dungeon",
             "Life": "400", "Defense": "50"}},
        ]
        result = merge_bone_family_variants([armored, heavy, rusty, *rusty_variants])
        self.assertEqual(len(result), 2)
        armored_result = next(row for row in result if row["name"] == "Armored Skeleton")
        self.assertEqual(len(armored_result["variants"]), 1)
        self.assertEqual(armored_result["variants"][0]["name"], "Heavy Skeleton")
        rusty_result = next(row for row in result if row["name"] == "Rusty Armored Bones")
        self.assertEqual(rusty_result["stats"], {
            "Type": "undead Enemy", "Environment": "Dungeon",
        })
        self.assertEqual(len(rusty_result["variants"]), 2)

    def test_set_bonus_only_entries_are_removed(self):
        from scripts.build_data import drop_set_bonus_listings

        rows = [
            {"name": "Molten Armor Set Bonus"},
            {"name": "Armor set bonuses"},
            {"name": "Molten Helmet"},
        ]
        self.assertEqual([row["name"] for row in drop_set_bonus_listings(rows)], ["Molten Helmet"])


class EnemyFamilyVariantTests(unittest.TestCase):
    def test_canonical_page_tiers_merge_and_keep_individual_stats(self):
        from scripts.build_data import merge_enemy_family_variants

        rows = [
            {"id": "npc-goblin-t1", "name": "Etherian Goblin (T1)", "category": "enemies",
             "sourceUrl": "https://terraria.wiki.gg/wiki/Etherian_Goblin",
             "stats": {"Life": "30", "Defense": "14"}},
            {"id": "npc-goblin-t2", "name": "Etherian Goblin (T2)", "category": "enemies",
             "sourceUrl": "https://terraria.wiki.gg/wiki/Etherian_Goblin",
             "stats": {"Life": "170", "Defense": "20"}},
            {"id": "npc-goblin-t3", "name": "Etherian Goblin (T3)", "category": "enemies",
             "sourceUrl": "https://terraria.wiki.gg/wiki/Etherian_Goblin",
             "stats": {"Life": "560", "Defense": "28"}},
        ]
        result = merge_enemy_family_variants(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["name"], "Etherian Goblin")
        self.assertEqual([v["name"] for v in result[0]["variants"]], ["T1", "T2", "T3"])
        self.assertEqual(result[0]["stats"], {})
        self.assertEqual(result[0]["variants"][0]["stats"]["Life"], "30")

    def test_does_not_merge_unrelated_parenthetical_entry(self):
        from scripts.build_data import merge_enemy_family_variants

        rows = [{
            "id": "npc-owl-mimic", "name": "Owl (Mimic)", "category": "enemies",
            "sourceUrl": "https://terraria.wiki.gg/wiki/Owl_Mimic",
            "stats": {"Life": "100"},
        }]
        result = merge_enemy_family_variants(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["name"], "Owl (Mimic)")


class SegmentedEntityComponentTests(unittest.TestCase):
    def test_blood_eel_parts_merge_into_sprite_matched_family(self):
        from scripts.build_data import merge_entity_components

        parts = [
            {"id": "npc-blood-eel-blood-eel-head", "name": "Blood Eel (Blood Eel Head)",
             "category": "enemies", "stats": {"Defense": "0", "Life": "6000"}},
            {"id": "npc-blood-eel-blood-eel-body", "name": "Blood Eel (Blood Eel Body)",
             "category": "enemies", "stats": {"Defense": "30", "Life": "6000"}},
            {"id": "npc-blood-eel-blood-eel-tail", "name": "Blood Eel (Blood Eel Tail)",
             "category": "enemies", "stats": {"Defense": "40", "Life": "6000"}},
        ]
        result = merge_entity_components(parts)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "npc-blood-eel")
        self.assertEqual(result[0]["name"], "Blood Eel")
        self.assertEqual(
            {variant["name"] for variant in result[0]["variants"]},
            {"Blood Eel Head", "Blood Eel Body", "Blood Eel Tail"},
        )

    def test_numbered_body_segments_merge_but_eye_variants_do_not(self):
        from scripts.build_data import merge_entity_components

        dragon_parts = [
            {"id": "npc-phantasm-dragon-phantasm-dragon-head",
             "name": "Phantasm Dragon (Phantasm Dragon Head)",
             "category": "enemies", "stats": {}},
            {"id": "npc-phantasm-dragon-phantasm-dragon-body-1",
             "name": "Phantasm Dragon (Phantasm Dragon Body 1)",
             "category": "enemies", "stats": {}},
            {"id": "npc-phantasm-dragon-phantasm-dragon-body-2",
             "name": "Phantasm Dragon (Phantasm Dragon Body 2)",
             "category": "enemies", "stats": {}},
        ]
        demon_eye = {
            "id": "npc-demon-eye-cataract-eye", "name": "Demon Eye (Cataract Eye)",
            "category": "enemies", "stats": {},
        }
        result = merge_entity_components([*dragon_parts, demon_eye])
        self.assertEqual(len(result), 2)
        dragon = next(row for row in result if row["name"] == "Phantasm Dragon")
        self.assertEqual(len(dragon["variants"]), 3)
        self.assertIn(demon_eye, result)

    def test_segment_parts_merge_into_existing_boss_without_duplicate(self):
        from scripts.build_data import merge_entity_components

        boss = {"id": "boss-eater-of-worlds", "name": "Eater of Worlds",
                "category": "bosses", "stats": {"Life": "150"}}
        parts = [
            {"id": "npc-eater-of-worlds-eater-of-worlds-head",
             "name": "Eater of Worlds (Eater of Worlds Head)",
             "category": "enemies", "stats": {"Defense": "2"}},
            {"id": "npc-eater-of-worlds-eater-of-worlds-body",
             "name": "Eater of Worlds (Eater of Worlds Body)",
             "category": "enemies", "stats": {"Defense": "4"}},
            {"id": "npc-eater-of-worlds-eater-of-worlds-tail",
             "name": "Eater of Worlds (Eater of Worlds Tail)",
             "category": "enemies", "stats": {"Defense": "8"}},
        ]
        result = merge_entity_components([boss, *parts])
        self.assertEqual(len(result), 1)
        self.assertIs(result[0], boss)
        self.assertEqual(len(boss["variants"]), 3)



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


if __name__ == "__main__":
    unittest.main()
