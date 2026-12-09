import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing
from apps.catalog.views import COMPARE_MAX, _parse_compare_slugs


def png_file(name="phone.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (320, 480), "#1d4e89").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class MarketplaceTests(TestCase):
    def setUp(self):
        self.brand = Brand.objects.create(name="Apple", slug="apple", group="apple")
        self.seller = User.objects.create_user(
            phone="09121111111",
            password="Benq-demo-1404",
            role=User.Role.PERSONAL,
            city="تهران",
        )

    def test_home_renders(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "BENQ")
        self.assertContains(response, "گوشی مطمئن، معامله شفاف")

    def test_buyer_registration(self):
        from django.core.cache import cache

        cache.clear()
        login_url = reverse("accounts:login")
        phone_step = self.client.post(login_url, {"phone": "09122222222", "action": "continue"})
        self.assertEqual(phone_step.status_code, 302)
        response = self.client.post(
            login_url,
            {
                "first_name": "کاربر",
                "last_name": "خریدار",
                "phone": "09122222222",
                "city": "تهران",
                "role": "buyer",
                "shop_name": "",
                "password1": "Benq-demo-1404",
                "password2": "Benq-demo-1404",
                "action": "continue",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(phone="09122222222", role=User.Role.BUYER).exists())
    def test_pending_listing_is_hidden_until_published(self):
        self.client.login(phone="09121111111", password="Benq-demo-1404")
        response = self.client.post(
            reverse("catalog:create"),
            {
                "brand": self.brand.pk,
                "model_name": "Nova Test X",
                "storage_gb": 128,
                "ram_gb": 4,
                "color": "مشکی",
                "condition": Listing.Condition.GOOD,
                "battery_health": 90,
                "repair_status": Listing.RepairStatus.ORIGINAL,
                "registry_status": Listing.RegistryStatus.REGISTERED,
                "accessories": "کابل",
                "price": 25000000,
                "city": "تهران",
                "description": "گوشی سالم است و برای فروش در تهران آگهی شده.",
                "images": png_file(),
            },
        )
        self.assertEqual(response.status_code, 302)
        listing = Listing.objects.get(model_name="Nova Test X")
        self.assertEqual(listing.status, Listing.Status.PENDING)
        home = self.client.get(reverse("core:home"))
        self.assertNotContains(home, "Nova Test X")
        self.client.logout()
        hidden = self.client.get(listing.get_absolute_url())
        self.assertEqual(hidden.status_code, 404)
        listing.status = Listing.Status.PUBLISHED
        listing.save(update_fields=["status"])
        from django.utils import timezone

        listing.published_at = timezone.now()
        listing.save(update_fields=["published_at"])
        visible = self.client.get(listing.get_absolute_url())
        self.assertEqual(visible.status_code, 200)
        self.assertNotContains(visible, "tel:09121111111")
        self.client.login(phone="09121111111", password="Benq-demo-1404")
        revealed = self.client.get(listing.get_absolute_url())
        self.assertContains(revealed, "tel:09121111111")

    def test_rejects_fake_image(self):
        self.client.login(phone="09121111111", password="Benq-demo-1404")
        fake = SimpleUploadedFile("note.png", b"<html>not-an-image</html>", content_type="image/png")
        response = self.client.post(
            reverse("catalog:create"),
            {
                "brand": self.brand.pk,
                "model_name": "Pixel 8",
                "storage_gb": 128,
                "ram_gb": 8,
                "color": "آبی",
                "condition": Listing.Condition.GOOD,
                "battery_health": "",
                "repair_status": Listing.RepairStatus.ORIGINAL,
                "registry_status": Listing.RegistryStatus.UNKNOWN,
                "accessories": "",
                "price": 18000000,
                "city": "اصفهان",
                "description": "توضیح کافی برای رد شدن فایل جعلی تصویر در اعتبارسنجی.",
                "images": fake,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Listing.objects.filter(model_name="Pixel 8").exists())

    def test_public_api_has_no_phone(self):
        Listing.objects.create(
            seller=self.seller,
            brand=self.brand,
            model_name="iPhone 12",
            slug="iphone-12-test",
            storage_gb=64,
            ram_gb=4,
            color="سفید",
            color_hex="#f4f4f5",
            condition=Listing.Condition.GOOD,
            repair_status=Listing.RepairStatus.ORIGINAL,
            registry_status=Listing.RegistryStatus.REGISTERED,
            price=20000000,
            city="تهران",
            description="توضیح نمونه برای رابط عمومی آگهی‌ها در آزمون.",
            seller_kind=Listing.SellerKind.PERSONAL,
            status=Listing.Status.PUBLISHED,
        )
        response = self.client.get("/api/listings/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "iPhone 12")
        self.assertNotContains(response, "09121111111")

    def test_city_filter(self):
        Listing.objects.create(
            seller=self.seller,
            brand=self.brand,
            model_name="iPhone 15",
            slug="iphone-15-test",
            storage_gb=128,
            ram_gb=6,
            color="آبی",
            color_hex="#1d4e89",
            condition=Listing.Condition.LIKE_NEW,
            repair_status=Listing.RepairStatus.ORIGINAL,
            registry_status=Listing.RegistryStatus.REGISTERED,
            price=70000000,
            city="اصفهان",
            description="آگهی اصفهان برای آزمون فیلتر شهر در فهرست گوشی‌ها.",
            seller_kind=Listing.SellerKind.PERSONAL,
            status=Listing.Status.PUBLISHED,
        )
        response = self.client.get(reverse("catalog:list"), {"city": "اصفهان"})
        self.assertContains(response, "iPhone 15")
        other = self.client.get(reverse("catalog:list"), {"city": "یزد"})
        self.assertNotContains(other, "iPhone 15")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class CompareTests(TestCase):
    def setUp(self):
        self.brand = Brand.objects.create(name="Samsung", slug="samsung-cmp", group="android")
        self.seller = User.objects.create_user(
            phone="09123334444",
            password="Benq-demo-1404",
            role=User.Role.PERSONAL,
            city="تهران",
        )
        self.listings = [
            self._make_listing("cmp-a", "Galaxy A", 256, 8, 40_000_000),
            self._make_listing("cmp-b", "Galaxy B", 128, 6, 30_000_000),
            self._make_listing("cmp-c", "Galaxy C", 512, 12, 55_000_000),
            self._make_listing("cmp-d", "Galaxy D", 64, 4, 18_000_000),
            self._make_listing("cmp-e", "Galaxy E", 256, 8, 42_000_000),
        ]

    def _make_listing(self, slug, model_name, storage, ram, price):
        return Listing.objects.create(
            seller=self.seller,
            brand=self.brand,
            model_name=model_name,
            slug=slug,
            storage_gb=storage,
            ram_gb=ram,
            color="مشکی",
            color_hex="#1c1c1e",
            condition=Listing.Condition.GOOD,
            battery_health=90,
            repair_status=Listing.RepairStatus.ORIGINAL,
            registry_status=Listing.RegistryStatus.REGISTERED,
            accessories="کابل",
            price=price,
            city="تهران",
            description="آگهی تست قابلیت مقایسه محصولات BENQ.",
            seller_kind=Listing.SellerKind.PERSONAL,
            status=Listing.Status.PUBLISHED,
            published_at=timezone.now(),
        )

    def test_parse_compare_slugs_dedupes_and_caps(self):
        self.assertEqual(_parse_compare_slugs("a,b,a,c,d,e"), ["a", "b", "c", "d"])
        self.assertEqual(len(_parse_compare_slugs("a,b,c,d,e")), COMPARE_MAX)

    def test_compare_page_requires_two_listings_for_table(self):
        response = self.client.get(reverse("catalog:compare"), {"slugs": "cmp-a"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["can_compare"])
        self.assertContains(response, "یک گوشی دیگر انتخاب کنید")

    def test_compare_page_renders_table_for_two_or_more(self):
        response = self.client.get(reverse("catalog:compare"), {"slugs": "cmp-a,cmp-b"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["can_compare"])
        self.assertContains(response, "Galaxy A")
        self.assertContains(response, "Galaxy B")
        self.assertContains(response, "حافظه داخلی")
        self.assertContains(response, "فقط نمایش تفاوت‌ها")
        self.assertContains(response, 'data-different="1"')

    def test_compare_ignores_unpublished_and_unknown_slugs(self):
        draft = self._make_listing("cmp-draft", "Draft Phone", 128, 4, 12_000_000)
        draft.status = Listing.Status.DRAFT
        draft.published_at = None
        draft.save(update_fields=["status", "published_at"])
        response = self.client.get(
            reverse("catalog:compare"),
            {"slugs": "cmp-a,cmp-draft,missing-slug,cmp-b"},
        )
        self.assertEqual([listing.slug for listing in response.context["listings"]], ["cmp-a", "cmp-b"])
        self.assertIn("cmp-draft", response.context["missing_slugs"])
        self.assertIn("missing-slug", response.context["missing_slugs"])

    def test_compare_caps_at_four_listings(self):
        response = self.client.get(
            reverse("catalog:compare"),
            {"slugs": "cmp-a,cmp-b,cmp-c,cmp-d,cmp-e"},
        )
        self.assertEqual(len(response.context["listings"]), 4)
        self.assertEqual(response.context["slots_left"], 0)

    def test_listing_card_exposes_cart_button(self):
        response = self.client.get(reverse("catalog:list"))
        self.assertContains(response, "ورود برای خرید")
        self.assertContains(response, reverse("orders:cart_add", kwargs={"slug": "cmp-a"}), count=0)
        self.assertNotContains(response, 'data-compare-toggle')
        buyer = User.objects.create_user(
            phone="09126667777",
            password="Benq-demo-1404",
            role=User.Role.BUYER,
            city="تهران",
        )
        self.client.force_login(buyer)
        logged_in = self.client.get(reverse("catalog:list"))
        self.assertContains(logged_in, "افزودن به سبد خرید")
        self.assertContains(logged_in, reverse("orders:cart_add", kwargs={"slug": "cmp-a"}))

    def test_detail_page_has_cart_and_compare_icon(self):
        buyer = User.objects.create_user(
            phone="09125556666",
            password="Benq-demo-1404",
            role=User.Role.BUYER,
            city="تهران",
        )
        self.client.force_login(buyer)
        response = self.client.get(self.listings[0].get_absolute_url())
        self.assertContains(response, "افزودن به سبد خرید")
        self.assertNotContains(response, "مقایسه با گوشی‌های دیگر")
        self.assertContains(response, "compare-icon")
        self.assertContains(response, 'data-compare-toggle')
        self.assertContains(response, 'data-slug="cmp-a"')
