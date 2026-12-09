from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from apps.content import texts
from apps.content.models import Banner, SiteText


@receiver([post_save, post_delete], sender=SiteText)
def refresh_text_cache(sender, **kwargs):
    texts.clear_cache()


@receiver(pre_save, sender=Banner)
def replace_banner_file(sender, instance, **kwargs):
    if not instance.pk:
        return
    previous = Banner.objects.filter(pk=instance.pk).first()
    if previous and previous.image and previous.image != instance.image:
        previous.image.delete(save=False)


@receiver(post_delete, sender=Banner)
def remove_banner_file(sender, instance, **kwargs):
    if instance.image:
        instance.image.delete(save=False)
