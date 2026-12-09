from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    NumericPasswordValidator,
    UserAttributeSimilarityValidator,
)
from django.core.exceptions import ValidationError


class PersianUserAttributeSimilarityValidator(UserAttributeSimilarityValidator):
    def validate(self, password, user=None):
        try:
            super().validate(password, user)
        except ValidationError:
            raise ValidationError("رمز عبور بیش از حد به اطلاعات حساب شبیه است.") from None

    def get_help_text(self):
        return "رمز عبور نباید شبیه شماره موبایل یا نام شما باشد."


class PersianMinimumLengthValidator(MinimumLengthValidator):
    def validate(self, password, user=None):
        if len(password) < self.min_length:
            raise ValidationError(f"رمز عبور باید حداقل {self.min_length} کاراکتر باشد.")

    def get_help_text(self):
        return f"رمز عبور باید حداقل {self.min_length} کاراکتر باشد."


class PersianCommonPasswordValidator(CommonPasswordValidator):
    def validate(self, password, user=None):
        try:
            super().validate(password, user)
        except ValidationError:
            raise ValidationError("این رمز عبور بیش از حد ساده است.") from None

    def get_help_text(self):
        return "از یک رمز عبور ساده و رایج استفاده نکنید."


class PersianNumericPasswordValidator(NumericPasswordValidator):
    def validate(self, password, user=None):
        try:
            super().validate(password, user)
        except ValidationError:
            raise ValidationError("رمز عبور نمی‌تواند فقط عدد باشد.") from None

    def get_help_text(self):
        return "رمز عبور نمی‌تواند فقط عدد باشد."
