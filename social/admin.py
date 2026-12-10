from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import *

# Register your models here.

admin.site.site_header = 'مدیریت شبکه اجتماعی'
admin.site.site_title = 'پنل مدیریت'
admin.site.index_title = 'به پنل مدیریت خوش آمدید'


class ImageInline(admin.TabularInline):
    model = Image
    extra = 0


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'phone', 'first_name', 'last_name', 'is_staff')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('اطلاعات تکمیلی', {'fields': ('date_of_birth', 'bio', 'photo', 'job', 'phone')}),
    )


@admin.action(description='غیرفعال کردن پست‌های انتخاب‌شده')
def make_deactivation(modeladmin, request, queryset):
    result = queryset.update(active=False)
    modeladmin.message_user(request, f'{result} پست غیرفعال شد')


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ['author', 'created', 'description', 'active']
    list_filter = ['active', 'created']
    ordering = ['created']
    search_fields = ['description']
    inlines = [ImageInline, CommentInline]
    actions = [make_deactivation]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ['post', 'name', 'created', 'active']
    list_filter = ['active', 'created', 'updated']
    search_fields = ['name', 'body']
    list_editable = ['active']


@admin.register(Image)
class ImageAdmin(admin.ModelAdmin):
    list_display = ['post', 'title', 'created']


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ['user_from', 'user_to', 'created']
    list_filter = ['created']


@admin.action(description='علامت‌گذاری به‌عنوان «در حال بررسی»')
def mark_in_progress(modeladmin, request, queryset):
    result = queryset.update(status=Ticket.Status.IN_PROGRESS)
    modeladmin.message_user(request, f'{result} تیکت در حال بررسی شد')


@admin.action(description='علامت‌گذاری به‌عنوان «بسته شد»')
def mark_closed(modeladmin, request, queryset):
    result = queryset.update(status=Ticket.Status.CLOSED)
    modeladmin.message_user(request, f'{result} تیکت بسته شد')


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['subject', 'name', 'phone', 'email', 'status', 'created']
    list_filter = ['status', 'subject', 'created']
    list_editable = ['status']
    search_fields = ['name', 'email', 'phone', 'message']
    readonly_fields = ['created']
    date_hierarchy = 'created'
    actions = [mark_in_progress, mark_closed]
