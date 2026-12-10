from django.db import models
from django.contrib.auth.models import AbstractUser
from taggit.managers import TaggableManager
from django.urls import reverse
from django_resized import ResizedImageField
# Create your models here.

class User(AbstractUser):
    date_of_birth = models.DateField(verbose_name='تاریخ تولد', blank=True, null=True)
    bio = models.TextField(verbose_name='بایو', blank=True, null=True)
    photo = models.ImageField(upload_to='account_images/', verbose_name='عکس پروفایل', blank=True, null=True)
    job = models.CharField(max_length=250, verbose_name='شغل', blank=True, null=True)
    phone = models.CharField(max_length=11, verbose_name='شماره موبایل', blank=True, null=True)
    following = models.ManyToManyField('self', through='Contact', related_name="followers", symmetrical=False,
                                       blank=True, verbose_name='دنبال‌شونده‌ها')

    class Meta:
        verbose_name = 'کاربر'
        verbose_name_plural = 'کاربران'

    def get_followers(self):
        return [contact.user_from for contact in self.rel_to_set.all().order_by('-created')]

    def get_followings(self):
        return [contact.user_to for contact in self.rel_from_set.all().order_by('-created')]


class Post(models.Model):
    # relations
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_posts', verbose_name="نویسنده")
    # data fields
    description = models.TextField(verbose_name="توضیحات")
    # date
    created = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")
    updated = models.DateTimeField(auto_now=True, verbose_name="تاریخ ویرایش")
    likes = models.ManyToManyField(User, related_name="liked_posts", blank=True, verbose_name="لایک‌ها")
    saved_by = models.ManyToManyField(User, related_name="saved_posts", blank=True, verbose_name="ذخیره‌شده توسط")
    total_likes = models.PositiveIntegerField(default=0, verbose_name="تعداد لایک")
    total_saves = models.PositiveIntegerField(default=0, verbose_name="تعداد ذخیره")
    active = models.BooleanField(default=True, verbose_name="فعال")
    tags = TaggableManager(verbose_name="برچسب‌ها")

    class Meta:
        ordering = ['-created']
        indexes = [
            models.Index(fields=['-created']),
            models.Index(fields=['-total_likes'])
        ]
        verbose_name = "پست"
        verbose_name_plural = "پست‌ها"

    def __str__(self):
        return f"{self.author.username}: {self.description[:30]}"

    def get_absolute_url(self):
        return reverse('social:post_detail', args=[self.id])


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments", verbose_name="پست")
    name = models.CharField(max_length=250, verbose_name="نام")
    body = models.TextField(verbose_name="متن کامنت")
    created = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")
    updated = models.DateTimeField(auto_now=True, verbose_name="تاریخ ویرایش")
    active = models.BooleanField(default=False, verbose_name="وضعیت")

    class Meta:
        ordering = ['-created']
        indexes = [models.Index(fields=['-created'])]
        verbose_name = "کامنت"
        verbose_name_plural = "کامنت‌ها"

    def __str__(self):
        return f"{self.name}: {self.post}"


class Image(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="images", verbose_name="پست")
    image_file = ResizedImageField(upload_to='post_images/', size=[500, 500], quality=75, crop=['middle', 'center'],
                                   null=True, blank=True, verbose_name="فایل تصویر")
    title = models.CharField(max_length=200, verbose_name="عنوان", null=True, blank=True)
    description = models.TextField(verbose_name="توضیحات", null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")

    class Meta:
        ordering = ['-created']
        indexes = [models.Index(fields=['-created'])]
        verbose_name = "تصویر"
        verbose_name_plural = "تصویرها"

    def delete(self, *args, **kwargs):
        storage, path = self.image_file.storage, self.image_file.path
        storage.delete(path)
        super().delete(*args, **kwargs)

    def __str__(self):
        return self.title if self.title else "None"


class Contact(models.Model):
    user_from = models.ForeignKey(User, related_name='rel_from_set', on_delete=models.CASCADE,
                                  verbose_name="دنبال‌کننده")  # یوزری که داره فالو میکنه
    user_to = models.ForeignKey(User, related_name='rel_to_set', on_delete=models.CASCADE,
                                verbose_name="دنبال‌شونده")  # یوزری که داره فالو میشه
    # فیلد های اضافی
    created = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")

    class Meta:
        indexes = [models.Index(fields=['-created'])]
        ordering = ['-created']
        verbose_name = "رابطه‌ی دنبال کردن"
        verbose_name_plural = "رابطه‌های دنبال کردن"

    def __str__(self):
        return f"{self.user_from} follows {self.user_to}"


class Ticket(models.Model):
    class Status(models.TextChoices):
        NEW = 'new', 'جدید'
        IN_PROGRESS = 'in_progress', 'در حال بررسی'
        CLOSED = 'closed', 'بسته شد'

    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name='tickets', verbose_name="کاربر")
    name = models.CharField(max_length=250, verbose_name="نام")
    email = models.EmailField(verbose_name="ایمیل")
    phone = models.CharField(max_length=11, verbose_name="شماره موبایل")
    subject = models.CharField(max_length=50, verbose_name="موضوع")
    message = models.TextField(verbose_name="پیام")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, verbose_name="وضعیت")
    created = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ثبت")

    class Meta:
        ordering = ['-created']
        indexes = [models.Index(fields=['-created'])]
        verbose_name = "تیکت"
        verbose_name_plural = "تیکت‌ها"

    def __str__(self):
        return f"{self.subject} - {self.name}"
