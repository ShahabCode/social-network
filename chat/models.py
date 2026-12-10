from django.conf import settings
from django.db import models


class Message(models.Model):
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='sent_messages',
                               on_delete=models.CASCADE, verbose_name='فرستنده')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='received_messages',
                                 on_delete=models.CASCADE, verbose_name='گیرنده')
    content = models.TextField(verbose_name='متن پیام')
    created = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ارسال')
    is_read = models.BooleanField(default=False, verbose_name='خوانده شده')

    class Meta:
        ordering = ['-created']
        indexes = [models.Index(fields=['receiver', 'is_read'])]
        verbose_name = 'پیام'
        verbose_name_plural = 'پیام‌ها'

    def __str__(self):
        return self.content[:10]
