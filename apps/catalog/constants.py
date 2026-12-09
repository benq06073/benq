CITIES = [
    "تهران",
    "کرج",
    "اصفهان",
    "مشهد",
    "شیراز",
    "تبریز",
    "اهواز",
    "قم",
    "کرمانشاه",
    "رشت",
    "ارومیه",
    "یزد",
    "کرمان",
    "همدان",
    "اراک",
]

PHONE_COLORS = [
    ("مشکی", "#1c1c1e"),
    ("سفید", "#f4f4f5"),
    ("آبی", "#1d4e89"),
    ("سبز", "#1f7a4d"),
    ("بنفش", "#5b3a8c"),
    ("طلایی", "#b0893e"),
    ("نقره‌ای", "#c5c9ce"),
    ("قرمز", "#9b2c2c"),
]
COLOR_HEX = dict(PHONE_COLORS)

STORAGE_CHOICES = [32, 64, 128, 256, 512, 1024]
RAM_CHOICES = [2, 3, 4, 6, 8, 12, 16]

BRAND_GROUPS = [
    ("apple", "Apple"),
    ("samsung", "Samsung"),
    ("xiaomi", "Xiaomi"),
    ("other", "سایر برندها"),
]

PRODUCT_CATEGORIES = [
    ("phone", "گوشی موبایل"),
    ("accessory", "لوازم جانبی"),
]

HOME_GROUPS = [
    ("apple", "Apple", "گوشی‌های اپل"),
    ("samsung", "Samsung", "گوشی‌های سامسونگ"),
    ("xiaomi", "Xiaomi", "گوشی‌های شیائومی"),
    ("other", "سایر برندها", "گوگل، ناتینگ و برندهای دیگر"),
]
