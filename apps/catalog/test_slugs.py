from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.catalog.slugs import (
    assign_listing_slug,
    build_listing_slug,
    listing_code,
    listing_slug_source,
    temporary_listing_slug,
)


class ListingSlugTests(SimpleTestCase):
    def test_code_is_benq_prefixed_and_zero_padded(self):
        self.assertEqual(listing_code(15), "bq-000015")
        self.assertEqual(listing_code(1234567), "bq-1234567")

    def test_slug_starts_with_benq_code_then_brand_and_model(self):
        slug = build_listing_slug("samsung", "Galaxy S25 FE", 15)
        self.assertEqual(slug, "bq-000015-samsung-galaxy-s25-fe")

    def test_slug_never_uses_digikala_prefix(self):
        slug = build_listing_slug("apple", "iPhone 17", 20)
        self.assertTrue(slug.startswith("bq-"))
        self.assertNotIn("dk-", slug)

    def test_persian_only_model_falls_back_to_brand(self):
        slug = build_listing_slug("samsung", "گوشی سامسونگ", 16)
        self.assertEqual(slug, "bq-000016-samsung")

    def test_temporary_slug_is_unique(self):
        self.assertNotEqual(temporary_listing_slug(), temporary_listing_slug())

    def test_assign_listing_slug_prefers_english_name(self):
        listing = SimpleNamespace(
            pk=29,
            model_name="کاور سامورایی Stone",
            model_name_en="Samurai Stone Cover for Galaxy A56",
            brand=SimpleNamespace(slug="samsung"),
            slug="tmp",
        )
        assign_listing_slug(listing)
        self.assertEqual(
            listing.slug,
            "bq-000029-samsung-samurai-stone-cover-for-galaxy-a56",
        )
        self.assertEqual(listing_slug_source(listing), listing.model_name_en)

    def test_assign_listing_slug_requires_pk(self):
        listing = SimpleNamespace(pk=None, model_name="X", model_name_en="", brand=SimpleNamespace(slug="apple"))
        with self.assertRaises(ValueError):
            assign_listing_slug(listing)
