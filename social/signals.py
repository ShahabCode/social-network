from django.core.mail import send_mail
from django.db.models.signals import m2m_changed, post_delete
from django.dispatch import receiver
from .models import Post

@receiver(m2m_changed, sender=Post.likes.through)
def users_like_changed(sender, instance, action, **kwargs):
    instance.total_likes = instance.likes.count()
    instance.save()


@receiver(post_delete, sender=Post)
def post_deleted(sender, instance, **kwargs):
    author = instance.author
    subject = f"Your Post Has Been Deleted"
    message = f"Your Post Has Been Deleted (Id:{instance.id})"
    send_mail(subject, message, 'socialnetwork.shahab.dev@gmail.com', ['shanixhunt@gmail.com'],
              fail_silently=False)


@receiver(m2m_changed, sender=Post.saved_by.through)
def users_save_changed(sender, instance, **kwargs):
    instance.total_saves = instance.saved_by.count()
    instance.save()