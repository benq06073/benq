from django import forms

from apps.messaging.models import Message

MAX_MESSAGE_LENGTH = 2000


def clean_message_body(text):
    body = (text or "").strip()
    if not body:
        raise forms.ValidationError("متن پیام خالی است.")
    if len(body) > MAX_MESSAGE_LENGTH:
        raise forms.ValidationError(f"پیام نباید بیشتر از {MAX_MESSAGE_LENGTH} نویسه باشد.")
    return body


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ["body"]
        labels = {"body": "پیام شما"}
        widgets = {
            "body": forms.Textarea(
                attrs={"rows": 3, "maxlength": MAX_MESSAGE_LENGTH, "placeholder": "پیام خود را بنویسید..."}
            ),
        }

    def clean_body(self):
        return clean_message_body(self.cleaned_data.get("body"))
